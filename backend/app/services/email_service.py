"""
Email Monitoring and Recruitment Email Classification Service (Workflow D).

- Encrypts stored mailbox credentials using Fernet (never plaintext).
- Classifies recruitment emails with confidence scores.
- Only auto-updates application status on high confidence (>= 0.85).
- Never executes instructions embedded in incoming emails.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decrypt_value, encrypt_value
from app.models import (
    Application,
    ApplicationStatusHistory,
    EmailConnection,
    EmailEvent,
    Job,
    Notification,
)

CLASSIFICATION_RULES = [
    ("OFFER_LETTER", "OFFER_RECEIVED", ["pleased to offer", "offer letter", "compensation package", "formal offer"], 0.90),
    ("INTERVIEW_INVITATION", "INTERVIEW_SCHEDULED", ["schedule an interview", "interview invitation", "invite you to interview", "calendly.com"], 0.88),
    ("ASSESSMENT_INVITATION", "ASSESSMENT", ["coding assessment", "hackerrank", "codility", "online assessment", "take-home"], 0.88),
    ("REJECTION", "REJECTED", ["unfortunately", "not moving forward", "other candidates", "regret to inform"], 0.86),
    ("APPLICATION_CONFIRMATION", "APPLIED", ["thank you for applying", "application received", "we received your application"], 0.85),
    ("RECRUITER_REPLY", "RECRUITER_SCREENING", ["reaching out regarding", "quick chat", "screening call"], 0.72),
]


class EmailMonitoringService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def connect_mailbox(self, user_id: str, provider: str, host: str, username: str, password: str) -> EmailConnection:
        encrypted = {
            "host": host,
            "username": username,
            "secret": encrypt_value(password),
        }
        conn = (await self.db.execute(
            select(EmailConnection).where(EmailConnection.user_id == user_id)
        )).scalar_one_or_none()

        if conn:
            conn.provider = provider
            conn.encrypted_credentials = encrypted
            conn.connected = True
        else:
            conn = EmailConnection(
                user_id=user_id,
                provider=provider,
                encrypted_credentials=encrypted,
                connected=True,
            )
            self.db.add(conn)
        await self.db.commit()
        await self.db.refresh(conn)
        return conn

    async def classify_and_process_email(
        self,
        user_id: str,
        message_id: str,
        sender: str,
        subject: str,
        body: str,
        received_at: Optional[datetime] = None,
    ) -> EmailEvent:
        """Classify an incoming email, match to an application, and apply high-confidence updates."""
        text = f"{subject}\n{body[:2000]}".lower()
        classification = "OTHER"
        target_status: Optional[str] = None
        confidence = 0.30

        for label, mapped_status, keywords, base_conf in CLASSIFICATION_RULES:
            if any(kw in text for kw in keywords):
                classification = label
                target_status = mapped_status
                confidence = base_conf
                break

        # Match against user's applications (by company name or recruiter email)
        matched_app: Optional[Application] = None
        rows = (await self.db.execute(
            select(Application, Job)
            .join(Job, Application.job_id == Job.id)
            .where(Application.user_id == user_id)
        )).all()
        for app, job in rows:
            if (app.recruiter_email and app.recruiter_email.lower() in sender.lower()) or (
                job.company_name and job.company_name.lower() in text
            ):
                matched_app = app
                break

        event = EmailEvent(
            user_id=user_id,
            application_id=matched_app.id if matched_app else None,
            provider_message_id=message_id,
            classification=classification,
            confidence=confidence,
            event_metadata={
                "sender": sender[:255],
                "subject": subject[:255],
                "suggested_status": target_status,
            },
            received_at=received_at or datetime.now(timezone.utc),
            reviewed_by_user=False,
        )
        self.db.add(event)
        await self.db.flush()

        if matched_app and target_status:
            if confidence >= 0.85:
                prev = matched_app.status
                matched_app.status = target_status
                self.db.add(
                    ApplicationStatusHistory(
                        application_id=matched_app.id,
                        previous_status=prev,
                        new_status=target_status,
                        source="email_monitor",
                        notes=f"Auto-updated from email ({classification}, conf={confidence})",
                    )
                )
                event.reviewed_by_user = True
                self.db.add(
                    Notification(
                        user_id=user_id,
                        title=f"Email Update: {classification.replace('_', ' ').title()}",
                        message=f"Application status updated to {target_status} based on email: {subject[:100]}",
                        notification_type="email_update",
                        action_url="/applications",
                    )
                )
            else:
                self.db.add(
                    Notification(
                        user_id=user_id,
                        title="Review Recruitment Email",
                        message=f"Possible {classification} detected for '{subject[:80]}'. Please review.",
                        notification_type="email_review_needed",
                        action_url="/applications",
                    )
                )

        await self.db.commit()
        await self.db.refresh(event)
        return event

    async def sync_mailbox(self, user_id: str, limit: int = 20) -> dict:
        """Fetch recent emails over IMAP SSL (e.g. Gmail App Password) and classify new events."""
        import asyncio
        import email as email_lib
        from email.header import decode_header
        import imaplib

        conn = (await self.db.execute(
            select(EmailConnection).where(
                EmailConnection.user_id == user_id,
                EmailConnection.connected == True,
            )
        )).scalar_one_or_none()
        if not conn or not conn.encrypted_credentials:
            raise ValueError("Email integration is not connected")

        creds = conn.encrypted_credentials
        host = creds.get("host", "imap.gmail.com")
        username = creds.get("username", "")
        password = decrypt_value(creds.get("secret", ""))

        def _fetch_imap() -> list[dict]:
            messages = []
            with imaplib.IMAP4_SSL(host, 993) as client:
                client.login(username, password)
                client.select("INBOX")
                status, data = client.search(None, "ALL")
                if status != "OK" or not data or not data[0]:
                    return messages
                ids = data[0].split()[-limit:]
                for msg_id in reversed(ids):
                    st, msg_data = client.fetch(msg_id, "(RFC822)")
                    if st != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                        continue
                    raw_msg = email_lib.message_from_bytes(msg_data[0][1])
                    message_id = (raw_msg.get("Message-ID") or msg_id.decode()).strip()
                    sender = raw_msg.get("From", "")
                    raw_subj = raw_msg.get("Subject", "")
                    decoded_parts = decode_header(raw_subj)
                    subject = "".join(
                        part.decode(enc or "utf-8", errors="replace") if isinstance(part, bytes) else part
                        for part, enc in decoded_parts
                    )
                    body = ""
                    if raw_msg.is_multipart():
                        for part in raw_msg.walk():
                            if part.get_content_type() == "text/plain":
                                payload = part.get_payload(decode=True)
                                if payload:
                                    body = payload.decode(errors="replace")
                                    break
                    else:
                        payload = raw_msg.get_payload(decode=True)
                        if payload:
                            body = payload.decode(errors="replace")
                    messages.append({
                        "message_id": message_id,
                        "sender": sender,
                        "subject": subject,
                        "body": body,
                    })
            return messages

        fetched = await asyncio.to_thread(_fetch_imap)
        new_events = 0
        for item in fetched:
            existing = (await self.db.execute(
                select(EmailEvent).where(
                    EmailEvent.user_id == user_id,
                    EmailEvent.provider_message_id == item["message_id"],
                )
            )).scalar_one_or_none()
            if existing:
                continue
            await self.classify_and_process_email(
                user_id=user_id,
                message_id=item["message_id"],
                sender=item["sender"],
                subject=item["subject"],
                body=item["body"],
            )
            new_events += 1

        conn.last_sync_at = datetime.now(timezone.utc)
        await self.db.commit()
        return {"status": "synced", "fetched": len(fetched), "new_events": new_events, "last_sync_at": conn.last_sync_at}
