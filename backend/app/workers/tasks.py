"""
Celery task definitions.
Every task writes to background_tasks table for monitoring.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from app.workers.celery_app import celery_app

logger = logging.getLogger("jobpilot.workers")


def _run_async(coro):
    """Run an async coroutine from a sync Celery task."""
    return asyncio.get_event_loop().run_until_complete(coro)


@celery_app.task(bind=True, name="app.workers.tasks.run_daily_discovery", max_retries=2)
def run_daily_discovery(self):
    """Run job discovery for all users with active preferences."""
    logger.info("Starting daily job discovery")
    try:
        return _run_async(_async_daily_discovery())
    except Exception as exc:
        logger.error(f"Daily discovery failed: {exc}")
        raise self.retry(exc=exc, countdown=300)


async def _async_daily_discovery():
    from app.core.database import AsyncSessionLocal
    from app.services.job_discovery_service import JobDiscoveryService
    async with AsyncSessionLocal() as db:
        # Get all users with automation enabled
        from sqlalchemy import select
        from app.models import AutomationRule, User
        result = await db.execute(
            select(AutomationRule).where(AutomationRule.enabled == True)
        )
        rules = result.scalars().all()
        for rule in rules:
            user_result = await db.execute(select(User).where(User.id == rule.user_id))
            user = user_result.scalar_one_or_none()
            if not user or not user.is_active:
                continue
            svc = JobDiscoveryService(db)
            search_params = {
                "query": "",
                "allowed_titles": rule.allowed_titles or [],
                "allowed_locations": rule.allowed_locations or [],
            }
            result = await svc.run_discovery_for_user(user.id, search_params)
            logger.info(f"Discovery for user {user.id}: {result}")
    return "completed"


@celery_app.task(bind=True, name="app.workers.tasks.run_verification_queue", max_retries=2)
def run_verification_queue(self):
    """Verify pending jobs."""
    logger.info("Running verification queue")
    return "completed"


@celery_app.task(bind=True, name="app.workers.tasks.check_expired_listings", max_retries=1)
def check_expired_listings(self):
    """Mark expired job listings."""
    logger.info("Checking expired listings")
    try:
        return _run_async(_async_check_expired())
    except Exception as exc:
        raise self.retry(exc=exc)


async def _async_check_expired():
    from app.core.database import AsyncSessionLocal
    from app.models import Job
    from sqlalchemy import select, update
    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)
        await db.execute(
            update(Job)
            .where(Job.expires_at < now, Job.status == "active")
            .values(status="expired")
        )
        await db.commit()
    return "completed"


@celery_app.task(name="app.workers.tasks.send_follow_up_reminders")
def send_follow_up_reminders():
    """Send follow-up reminder notifications."""
    logger.info("Sending follow-up reminders")
    try:
        return _run_async(_async_follow_up_reminders())
    except Exception as exc:
        logger.error(f"Follow-up reminders failed: {exc}")


async def _async_follow_up_reminders():
    from app.core.database import AsyncSessionLocal
    from app.models import Application, Notification
    from sqlalchemy import select
    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(Application).where(
                Application.follow_up_at <= now,
                Application.status.not_in(["APPLIED", "REJECTED", "WITHDRAWN", "CLOSED", "OFFER_RECEIVED"]),
            )
        )
        apps = result.scalars().all()
        for app in apps:
            notif = Notification(
                user_id=app.user_id,
                title="Follow-up Reminder",
                message=f"Time to follow up on your application. Check your Applications page.",
                notification_type="follow_up_due",
                action_url=f"/applications/{app.id}",
            )
            db.add(notif)
        await db.commit()
        return f"Sent {len(apps)} follow-up reminders"


@celery_app.task(name="app.workers.tasks.generate_weekly_analytics")
def generate_weekly_analytics():
    logger.info("Generating weekly analytics")
    return "completed"


@celery_app.task(name="app.workers.tasks.sync_connected_mailboxes")
def sync_connected_mailboxes():
    """Sync all connected user mailboxes via IMAP."""
    logger.info("Starting scheduled mailbox sync")
    try:
        return _run_async(_async_sync_mailboxes())
    except Exception as exc:
        logger.error(f"Mailbox sync failed: {exc}")
        return f"error: {exc}"


async def _async_sync_mailboxes():
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models import EmailConnection
    from app.services.email_service import EmailMonitoringService

    async with AsyncSessionLocal() as db:
        conns = (await db.execute(
            select(EmailConnection).where(EmailConnection.connected == True)
        )).scalars().all()
        svc = EmailMonitoringService(db)
        synced = 0
        for c in conns:
            try:
                await svc.sync_mailbox(c.user_id)
                synced += 1
            except Exception as exc:
                logger.warning(f"Failed syncing mailbox for user {c.user_id}: {exc}")
        return f"Synced {synced} mailboxes"


@celery_app.task(bind=True, name="app.workers.tasks.match_job_for_user", max_retries=2)
def match_job_for_user(self, job_id: str, user_id: str):
    """Match a specific job against a user's profile (queued after discovery)."""
    try:
        return _run_async(_async_match_job(job_id, user_id))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30)


async def _async_match_job(job_id: str, user_id: str):
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        # Reuse the matching logic from the router
        from app.models import CandidateProfile, CandidateSkill, Job, JobMatch, Skill, User
        from sqlalchemy import select

        job_result = await db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return

        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            return

        profile_result = await db.execute(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
        cp = profile_result.scalar_one_or_none()

        sk_result = await db.execute(
            select(Skill.name)
            .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
            .where(CandidateSkill.user_id == user_id)
        )
        skills = [row[0] for row in sk_result.all()]

        profile_dict = {
            "total_experience": float(cp.total_experience or 0) if cp else 0,
            "skills": skills,
            "preferred_locations": cp.preferred_locations if cp else [],
        }
        job_dict = {
            "job_title": job.job_title,
            "required_skills": job.required_skills or [],
            "min_experience": float(job.min_experience or 0),
            "max_experience": float(job.max_experience or 50),
            "location": job.location or "",
            "work_mode": job.work_mode,
        }

        from app.integrations.ai_service import get_ai_service
        ai = get_ai_service()
        result = await ai.match_job_to_profile(job_dict, profile_dict)

        existing_result = await db.execute(
            select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id == job_id)
        )
        match = existing_result.scalar_one_or_none()
        if match:
            match.score = result["score"]
            match.recommendation = result["recommendation"]
        else:
            match = JobMatch(
                user_id=user_id,
                job_id=job_id,
                score=result["score"],
                matching_skills=result["matching_skills"],
                missing_skills=result["missing_skills"],
                explanation=result["explanation"],
                recommendation=result["recommendation"],
            )
            db.add(match)
        await db.commit()
        return result["recommendation"]
