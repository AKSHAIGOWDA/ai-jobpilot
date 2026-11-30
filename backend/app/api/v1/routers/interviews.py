"""Interviews router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import Application, Interview
from app.schemas.jobs import InterviewCreate, InterviewResponse

router = APIRouter()


@router.get("", response_model=list[InterviewResponse])
async def list_interviews(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Interview)
        .join(Application, Interview.application_id == Application.id)
        .where(Application.user_id == current_user.id)
        .order_by(Interview.scheduled_at)
    )
    return [InterviewResponse.model_validate(i) for i in result.scalars().all()]


@router.post("", response_model=InterviewResponse, status_code=201)
async def create_interview(data: InterviewCreate, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    # Verify application belongs to user
    app_result = await db.execute(
        select(Application).where(Application.id == data.application_id, Application.user_id == current_user.id)
    )
    if not app_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    interview = Interview(**data.model_dump())
    db.add(interview)
    await db.commit()
    await db.refresh(interview)
    return InterviewResponse.model_validate(interview)


@router.patch("/{interview_id}", response_model=InterviewResponse)
async def update_interview(
    interview_id: str,
    data: InterviewCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Interview)
        .join(Application, Interview.application_id == Application.id)
        .where(Interview.id == interview_id, Application.user_id == current_user.id)
    )
    interview = result.scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(interview, k, v)
    await db.commit()
    await db.refresh(interview)
    return InterviewResponse.model_validate(interview)
