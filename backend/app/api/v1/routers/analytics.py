"""Analytics router."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import Application, Interview, Job, JobMatch, JobVerification
from app.schemas.jobs import DashboardStats

router = APIRouter()


@router.get("/dashboard", response_model=DashboardStats)
async def dashboard_stats(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    uid = current_user.id

    # Total jobs
    total_jobs = (await db.execute(select(func.count(Job.id)))).scalar_one()

    # Verified jobs
    verified = (await db.execute(
        select(func.count(JobVerification.id))
        .where(JobVerification.user_id == uid, JobVerification.status.in_(["VERIFIED", "LIKELY_LEGITIMATE"]))
    )).scalar_one()

    # Strong matches
    strong_matches = (await db.execute(
        select(func.count(JobMatch.id))
        .where(JobMatch.user_id == uid, JobMatch.recommendation == "STRONG_MATCH")
    )).scalar_one()

    # Applications submitted
    submitted = (await db.execute(
        select(func.count(Application.id))
        .where(Application.user_id == uid, Application.status == "APPLIED")
    )).scalar_one()

    # Interviews
    interviews = (await db.execute(
        select(func.count(Interview.id))
        .join(Application, Interview.application_id == Application.id)
        .where(Application.user_id == uid)
    )).scalar_one()

    # Offers
    offers = (await db.execute(
        select(func.count(Application.id))
        .where(Application.user_id == uid, Application.status == "OFFER_RECEIVED")
    )).scalar_one()

    total_apps = (await db.execute(
        select(func.count(Application.id)).where(Application.user_id == uid)
    )).scalar_one()

    success_rate = round(offers / max(total_apps, 1) * 100, 1)

    return DashboardStats(
        total_jobs_discovered=total_jobs,
        verified_jobs=verified,
        strong_matches=strong_matches,
        applications_submitted=submitted,
        interviews_scheduled=interviews,
        offers_received=offers,
        application_success_rate=success_rate,
    )


@router.get("/applications", response_model=list[dict])
async def application_stats(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Application.status, func.count(Application.id).label("count"))
        .where(Application.user_id == current_user.id)
        .group_by(Application.status)
    )
    return [{"status": row.status, "count": row.count} for row in result.all()]
