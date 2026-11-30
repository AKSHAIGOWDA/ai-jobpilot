"""Applications router."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import ApplicationDocument, ApplicationStatusHistory, Job
from app.repositories.job_repository import ApplicationRepository
from app.schemas.jobs import (
    ApplicationNoteCreate,
    ApplicationResponse,
    ApplicationStatusUpdate,
    FollowUpUpdate,
)

router = APIRouter()


@router.get("", response_model=dict)
async def list_applications(
    status: str = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApplicationRepository(db)
    apps, total = await repo.list_for_user(current_user.id, status=status, page=page, per_page=per_page)
    return {"items": [ApplicationResponse.model_validate(a) for a in apps], "total": total}


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    job_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApplicationRepository(db)
    existing = await repo.get_by_user_and_job(current_user.id, job_id)
    if existing:
        return ApplicationResponse.model_validate(existing)

    job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    app = await repo.create(
        user_id=current_user.id,
        job_id=job_id,
        status="SHORTLISTED",
        next_action=f"Review and apply at {job.application_url or job.original_url or 'company site'}",
    )
    db.add(
        ApplicationStatusHistory(
            application_id=app.id,
            previous_status=None,
            new_status="SHORTLISTED",
            source="user",
        )
    )
    await db.commit()
    await db.refresh(app)
    return ApplicationResponse.model_validate(app)


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(application_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ApplicationRepository(db)
    app = await repo.get_by_id(application_id, current_user.id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return ApplicationResponse.model_validate(app)


@router.post("/{application_id}/apply", response_model=dict)
async def prepare_or_submit_application(
    application_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Execute authorized application workflow for an application.
    If the job's source does not support automated submission, transitions to
    READY_TO_APPLY with the official application URL (never marks APPLIED falsely).
    """
    from app.services.automation_service import AutomationService
    svc = AutomationService(db)
    return await svc.process_application(application_id, current_user)


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
async def update_status(
    application_id: str,
    data: ApplicationStatusUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApplicationRepository(db)
    app = await repo.update_status(application_id, current_user.id, data.status, data.notes)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if data.status == "APPLIED" and not app.applied_at:
        app.applied_at = datetime.now(timezone.utc)
        app.submission_confirmed = True
        app.submission_method = app.submission_method or "manual_confirmed"
    await db.commit()
    return ApplicationResponse.model_validate(app)


@router.post("/{application_id}/notes", response_model=dict)
async def add_notes(
    application_id: str,
    data: ApplicationNoteCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApplicationRepository(db)
    app = await repo.get_by_id(application_id, current_user.id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    app.notes = data.notes
    await db.commit()
    return {"message": "Notes updated"}


@router.post("/{application_id}/follow-up", response_model=dict)
async def set_follow_up(
    application_id: str,
    data: FollowUpUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApplicationRepository(db)
    app = await repo.get_by_id(application_id, current_user.id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    app.follow_up_at = data.follow_up_at
    if data.notes:
        app.notes = data.notes
    await db.commit()
    return {"message": "Follow-up date set"}


@router.get("/{application_id}/documents", response_model=list[dict])
async def list_application_documents(
    application_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ApplicationRepository(db)
    app = await repo.get_by_id(application_id, current_user.id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    result = await db.execute(
        select(ApplicationDocument)
        .where(ApplicationDocument.application_id == application_id)
        .order_by(ApplicationDocument.created_at.desc())
    )
    return [
        {
            "id": d.id,
            "document_type": d.document_type,
            "version": d.version,
            "approved_by_user": d.approved_by_user,
            "generated_by": d.generated_by,
            "created_at": d.created_at,
        }
        for d in result.scalars().all()
    ]
