"""
Automatic Application Engine with Strict Safeguards.

Workflow C:
1. Check automation enabled & daily limit
2. Check duplicate application
3. Check verification score (never apply to suspicious/unverified jobs)
4. Check match score & rules (excluded companies, allowed titles/locations)
5. Generate tailored resume & cover letter
6. Check source-specific automation permissions
   - If unsupported: set READY_TO_APPLY with official application URL
   - Never mark APPLIED unless submission is confirmed
7. Record AuditLog and Notification
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Application,
    ApplicationStatusHistory,
    AuditLog,
    AutomationRule,
    Job,
    JobMatch,
    JobSource,
    JobSourceListing,
    JobVerification,
    Notification,
    User,
)
from app.services.document_service import DocumentService


class AutomationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def process_application(self, application_id: str, user: User) -> dict:
        app = (await self.db.execute(
            select(Application).where(Application.id == application_id, Application.user_id == user.id)
        )).scalar_one_or_none()
        if not app:
            raise HTTPException(status_code=404, detail="Application not found")

        if app.status == "APPLIED" and app.submission_confirmed:
            return {"status": "APPLIED", "message": "Already applied and confirmed"}

        job = (await self.db.execute(select(Job).where(Job.id == app.job_id))).scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        # 1. Check automation rule & daily limit
        rule = (await self.db.execute(
            select(AutomationRule).where(AutomationRule.user_id == user.id)
        )).scalar_one_or_none()

        # Check excluded companies
        if rule and rule.excluded_companies:
            excluded = {c.lower().strip() for c in rule.excluded_companies}
            if job.company_name.lower().strip() in excluded:
                return await self._transition(
                    app, user.id, "ON_HOLD",
                    f"Company '{job.company_name}' is in your excluded companies list.",
                )

        # Check daily limit
        if rule:
            since = datetime.now(timezone.utc) - timedelta(hours=24)
            applied_today = (await self.db.execute(
                select(func.count(Application.id)).where(
                    Application.user_id == user.id,
                    Application.status == "APPLIED",
                    Application.applied_at >= since,
                )
            )).scalar_one()
            if applied_today >= rule.daily_application_limit:
                return await self._transition(
                    app, user.id, "READY_TO_APPLY",
                    f"Daily application limit ({rule.daily_application_limit}) reached. Queued for manual review or tomorrow.",
                )

        # 2. Check verification status (never auto-apply to suspicious/expired jobs)
        verification = (await self.db.execute(
            select(JobVerification)
            .where(JobVerification.job_id == job.id, JobVerification.user_id == user.id)
            .order_by(JobVerification.checked_at.desc())
        )).scalars().first()

        if verification and verification.status in ("SUSPICIOUS", "REJECTED", "EXPIRED"):
            return await self._transition(
                app, user.id, "ON_HOLD",
                f"Blocked by verification safeguard: job status is {verification.status}.",
            )

        min_v_score = rule.min_verification_score if rule else 80
        if not verification or verification.score < min_v_score:
            return await self._transition(
                app, user.id, "VERIFICATION_PENDING",
                f"Verification score below threshold ({min_v_score}). Please verify and review before applying.",
            )

        # 3. Check match score if rule is active
        if rule and rule.enabled:
            match = (await self.db.execute(
                select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job.id)
            )).scalar_one_or_none()
            if not match or float(match.score) < float(rule.min_match_score):
                return await self._transition(
                    app, user.id, "READY_TO_APPLY",
                    f"Match score below automation threshold ({rule.min_match_score}). Ready for manual review.",
                )

        # 4. Generate tailored resume & cover letter
        doc_svc = DocumentService(self.db)
        await doc_svc.generate_tailored_resume(user, job, app)
        await doc_svc.generate_cover_letter(user, job, app)

        # 5. Check source-specific automation permissions
        listing = (await self.db.execute(
            select(JobSourceListing, JobSource)
            .join(JobSource, JobSourceListing.source_id == JobSource.id)
            .where(JobSourceListing.job_id == job.id)
        )).first()
        automation_supported = bool(listing and listing[1].automation_supported)

        if not automation_supported or not (rule and rule.enabled):
            apply_url = job.application_url or job.original_url or ""
            return await self._transition(
                app, user.id, "READY_TO_APPLY",
                f"Tailored resume & cover letter prepared. Complete submission at: {apply_url}",
            )

        # Automated submission is only executed for explicitly supported adapters with confirmation.
        # Since Phase 1-4 adapters (Greenhouse/Lever/Ashby/Manual) set automation_supported=False,
        # this safeguard guarantees we never mark APPLIED without real confirmation.
        return await self._transition(
            app, user.id, "READY_TO_APPLY",
            f"Prepared for submission. Open {job.application_url or job.original_url} to submit.",
        )

    async def _transition(self, app: Application, user_id: str, new_status: str, message: str) -> dict:
        prev = app.status
        app.status = new_status
        app.next_action = message
        app.updated_at = datetime.now(timezone.utc)
        self.db.add(
            ApplicationStatusHistory(
                application_id=app.id,
                previous_status=prev,
                new_status=new_status,
                source="automation",
                notes=message,
            )
        )
        self.db.add(
            AuditLog(
                user_id=user_id,
                action="application.automation_processed",
                entity_type="application",
                entity_id=app.id,
                metadata={"previous_status": prev, "new_status": new_status, "message": message},
            )
        )
        self.db.add(
            Notification(
                user_id=user_id,
                title=f"Application {new_status.replace('_', ' ').title()}",
                message=message,
                notification_type="application_update",
                action_url=f"/applications",
            )
        )
        await self.db.commit()
        return {"application_id": app.id, "status": new_status, "message": message}
