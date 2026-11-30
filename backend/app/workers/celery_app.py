"""
Celery application setup.
Falls back to in-process task execution when Redis is not available.
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "jobpilot",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=300,   # 5 minutes
    task_time_limit=600,        # 10 minutes hard
    task_max_retries=3,
    task_default_retry_delay=60,
)

# Beat schedule (Phase 5 — activated when Celery Beat runs)
celery_app.conf.beat_schedule = {
    "daily-job-discovery": {
        "task": "app.workers.tasks.run_daily_discovery",
        "schedule": crontab(hour=8, minute=0),
    },
    "twice-daily-verification": {
        "task": "app.workers.tasks.run_verification_queue",
        "schedule": crontab(hour="8,20", minute=30),
    },
    "expired-listing-check": {
        "task": "app.workers.tasks.check_expired_listings",
        "schedule": crontab(hour=1, minute=0),
    },
    "follow-up-reminders": {
        "task": "app.workers.tasks.send_follow_up_reminders",
        "schedule": crontab(hour=9, minute=0),
    },
    "weekly-analytics": {
        "task": "app.workers.tasks.generate_weekly_analytics",
        "schedule": crontab(hour=7, minute=0, day_of_week=1),
    },
    "email-mailbox-sync": {
        "task": "app.workers.tasks.sync_connected_mailboxes",
        "schedule": crontab(minute="*/30"),
    },
}
