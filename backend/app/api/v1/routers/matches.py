"""Matches router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import Job, JobMatch
from app.schemas.jobs import JobResponse, MatchResponse

router = APIRouter()


@router.get("", response_model=list[dict])
async def list_matches(
    min_score: float = Query(0, ge=0, le=100),
    recommendation: str = Query(None),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(JobMatch, Job)
        .join(Job, JobMatch.job_id == Job.id)
        .where(JobMatch.user_id == current_user.id, JobMatch.score >= min_score)
        .order_by(JobMatch.score.desc())
    )
    if recommendation:
        stmt = stmt.where(JobMatch.recommendation == recommendation)

    result = await db.execute(stmt)
    return [
        {
            "match": MatchResponse.model_validate(match),
            "job": JobResponse.model_validate(job),
        }
        for match, job in result.all()
    ]


@router.get("/{match_id}", response_model=dict)
async def get_match(match_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(JobMatch, Job)
        .join(Job, JobMatch.job_id == Job.id)
        .where(JobMatch.id == match_id, JobMatch.user_id == current_user.id)
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Match not found")
    match, job = row
    return {
        "match": MatchResponse.model_validate(match),
        "job": JobResponse.model_validate(job),
    }
