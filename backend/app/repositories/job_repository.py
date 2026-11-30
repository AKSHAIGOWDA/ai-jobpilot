"""
Job repository — user-scoped and shared job queries.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    Application,
    AutomationRule,
    Job,
    JobMatch,
    JobSource,
    JobSourceListing,
    JobVerification,
    Notification,
    SavedJob,
)


class JobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def compute_hash(company: str, title: str, location: str) -> str:
        key = f"{company.lower().strip()}|{title.lower().strip()}|{location.lower().strip() if location else ''}"
        return hashlib.sha256(key.encode()).hexdigest()

    async def get_by_id(self, job_id: str) -> Optional[Job]:
        result = await self.db.execute(
            select(Job)
            .where(Job.id == job_id)
            .options(selectinload(Job.source_listings))
        )
        return result.scalar_one_or_none()

    async def get_by_url(self, url: str) -> Optional[Job]:
        result = await self.db.execute(
            select(Job).where(or_(Job.original_url == url, Job.application_url == url))
        )
        return result.scalar_one_or_none()

    async def get_listing_by_source(self, source_id: str, source_job_id: str) -> Optional[JobSourceListing]:
        if not source_job_id:
            return None
        result = await self.db.execute(
            select(JobSourceListing).where(
                JobSourceListing.source_id == source_id,
                JobSourceListing.source_job_id == source_job_id,
            )
        )
        return result.scalar_one_or_none()

    async def touch_source_listing(self, listing: JobSourceListing) -> None:
        listing.last_seen_at = datetime.now(timezone.utc)
        await self.db.flush()

    async def find_similar_by_company_and_title(self, company: str, title: str) -> list[Job]:
        result = await self.db.execute(
            select(Job).where(
                func.lower(Job.company_name) == company.lower().strip(),
                func.lower(Job.job_title) == title.lower().strip(),
                Job.status != "deleted",
            )
        )
        return list(result.scalars().all())

    async def find_duplicate(self, company: str, title: str, location: str) -> Optional[Job]:
        h = self.compute_hash(company, title, location)
        result = await self.db.execute(
            select(Job).where(Job.normalized_hash == h, Job.status != "deleted")
        )
        return result.scalar_one_or_none()

    async def create(self, **kwargs) -> Job:
        if "company_name" in kwargs and "job_title" in kwargs:
            kwargs["normalized_hash"] = self.compute_hash(
                kwargs["company_name"],
                kwargs["job_title"],
                kwargs.get("location", ""),
            )
        job = Job(**kwargs)
        self.db.add(job)
        await self.db.flush()
        return job

    async def search(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None,
        min_exp: Optional[float] = None,
        max_exp: Optional[float] = None,
        work_mode: Optional[str] = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Job], int]:
        stmt = select(Job).where(Job.status == "active")
        if query:
            stmt = stmt.where(
                or_(
                    Job.job_title.ilike(f"%{query}%"),
                    Job.company_name.ilike(f"%{query}%"),
                    Job.description.ilike(f"%{query}%"),
                )
            )
        if location:
            stmt = stmt.where(Job.location.ilike(f"%{location}%"))
        if min_exp is not None:
            stmt = stmt.where(Job.max_experience >= min_exp)
        if max_exp is not None:
            stmt = stmt.where(Job.min_experience <= max_exp)
        if work_mode:
            stmt = stmt.where(Job.work_mode == work_mode)

        count_result = await self.db.execute(select(func.count()).select_from(stmt.subquery()))
        total = count_result.scalar_one()

        stmt = stmt.offset((page - 1) * per_page).limit(per_page).order_by(Job.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def add_source_listing(self, job_id: str, source_id: str, source_job_id: str, source_url: str, raw_data: dict) -> JobSourceListing:
        now = datetime.now(timezone.utc)
        listing = JobSourceListing(
            job_id=job_id,
            source_id=source_id,
            source_job_id=source_job_id,
            source_url=source_url,
            first_seen_at=now,
            last_seen_at=now,
            raw_data=raw_data,
        )
        self.db.add(listing)
        await self.db.flush()
        return listing


class JobSourceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_all_enabled(self) -> list[JobSource]:
        result = await self.db.execute(
            select(JobSource).where(JobSource.enabled == True)
        )
        return list(result.scalars().all())

    async def get_by_name(self, name: str) -> Optional[JobSource]:
        result = await self.db.execute(select(JobSource).where(JobSource.name == name))
        return result.scalar_one_or_none()

    async def upsert(self, name: str, source_type: str, **kwargs) -> JobSource:
        existing = await self.get_by_name(name)
        if existing:
            for k, v in kwargs.items():
                setattr(existing, k, v)
            await self.db.flush()
            return existing
        source = JobSource(name=name, source_type=source_type, **kwargs)
        self.db.add(source)
        await self.db.flush()
        return source


class ApplicationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, app_id: str, user_id: str) -> Optional[Application]:
        result = await self.db.execute(
            select(Application)
            .where(Application.id == app_id, Application.user_id == user_id)
            .options(
                selectinload(Application.job),
                selectinload(Application.resume),
                selectinload(Application.status_history),
                selectinload(Application.interviews),
                selectinload(Application.documents),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_user_and_job(self, user_id: str, job_id: str) -> Optional[Application]:
        result = await self.db.execute(
            select(Application).where(
                Application.user_id == user_id,
                Application.job_id == job_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(self, user_id: str, job_id: str, **kwargs) -> Application:
        app = Application(user_id=user_id, job_id=job_id, **kwargs)
        self.db.add(app)
        await self.db.flush()
        return app

    async def list_for_user(
        self,
        user_id: str,
        status: Optional[str] = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Application], int]:
        stmt = select(Application).where(Application.user_id == user_id)
        if status:
            stmt = stmt.where(Application.status == status)
        count_result = await self.db.execute(select(func.count()).select_from(stmt.subquery()))
        total = count_result.scalar_one()
        stmt = stmt.offset((page - 1) * per_page).limit(per_page).order_by(Application.created_at.desc())
        stmt = stmt.options(selectinload(Application.job))
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def update_status(self, app_id: str, user_id: str, new_status: str, notes: str = None) -> Optional[Application]:
        app = await self.get_by_id(app_id, user_id)
        if not app:
            return None
        from app.models import ApplicationStatusHistory
        history = ApplicationStatusHistory(
            application_id=app_id,
            previous_status=app.status,
            new_status=new_status,
            source="user",
            notes=notes,
        )
        self.db.add(history)
        app.status = new_status
        app.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return app


class NotificationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, user_id: str, title: str, message: str, notification_type: str, action_url: str = None) -> Notification:
        n = Notification(user_id=user_id, title=title, message=message, notification_type=notification_type, action_url=action_url)
        self.db.add(n)
        await self.db.flush()
        return n

    async def list_for_user(self, user_id: str, unread_only: bool = False, page: int = 1, per_page: int = 20) -> tuple[list[Notification], int]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))
        count_result = await self.db.execute(select(func.count()).select_from(stmt.subquery()))
        total = count_result.scalar_one()
        result = await self.db.execute(stmt.offset((page - 1) * per_page).limit(per_page).order_by(Notification.created_at.desc()))
        return list(result.scalars().all()), total

    async def mark_read(self, notification_id: str, user_id: str) -> None:
        await self.db.execute(
            update(Notification)
            .where(Notification.id == notification_id, Notification.user_id == user_id)
            .values(read_at=datetime.now(timezone.utc))
        )
