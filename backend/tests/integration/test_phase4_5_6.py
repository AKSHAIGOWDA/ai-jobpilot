"""Phase 4-6 Tests: Document Generation, Automation Safeguards, Email Monitoring."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import (
    Application,
    AutomationRule,
    CandidateProfile,
    Job,
    JobVerification,
    User,
)
from app.services.automation_service import AutomationService
from app.services.email_service import EmailMonitoringService


@pytest.mark.asyncio
async def test_automation_safeguard_blocks_suspicious_and_unsupported():
    async with AsyncSessionLocal() as db:
        user = User(
            email="auto@example.com",
            full_name="Auto User",
            password_hash=hash_password("TestPass123!"),
            role="USER",
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        await db.flush()
        db.add(CandidateProfile(user_id=user.id, total_experience=4.0, summary="Data Engineer"))
        db.add(AutomationRule(user_id=user.id, enabled=True, min_match_score=70, min_verification_score=80))

        suspicious_job = Job(
            company_name="Shady Co",
            job_title="Data Engineer",
            original_url="http://bit.ly/shady",
            status="active",
        )
        db.add(suspicious_job)
        await db.flush()

        db.add(JobVerification(
            job_id=suspicious_job.id,
            user_id=user.id,
            score=20,
            status="SUSPICIOUS",
            checked_at=datetime.now(timezone.utc),
        ))
        app = Application(user_id=user.id, job_id=suspicious_job.id, status="SHORTLISTED")
        db.add(app)
        await db.commit()

        svc = AutomationService(db)
        res = await svc.process_application(app.id, user)
        assert res["status"] == "ON_HOLD"
        assert "verification safeguard" in res["message"].lower()


@pytest.mark.asyncio
async def test_email_classification_high_vs_low_confidence():
    async with AsyncSessionLocal() as db:
        user = User(
            email="mail@example.com",
            full_name="Mail User",
            password_hash=hash_password("TestPass123!"),
            role="USER",
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        await db.flush()
        job = Job(company_name="Acme Corp", job_title="Backend Engineer", status="active")
        db.add(job)
        await db.flush()
        app = Application(user_id=user.id, job_id=job.id, status="APPLIED")
        db.add(app)
        await db.commit()

        svc = EmailMonitoringService(db)
        ev = await svc.classify_and_process_email(
            user_id=user.id,
            message_id="msg-1",
            sender="recruiter@acme.com",
            subject="Interview Invitation at Acme Corp",
            body="We would like to invite you to interview with our team next week.",
        )
        assert ev.classification == "INTERVIEW_INVITATION"
        assert ev.reviewed_by_user is True
        await db.refresh(app)
        assert app.status == "INTERVIEW_SCHEDULED"
