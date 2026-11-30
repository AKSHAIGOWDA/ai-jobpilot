"""Documents router — resume tailoring & cover letter generation."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import Application, Job
from app.services.document_service import DocumentService

router = APIRouter()


@router.post("/generate-resume", response_model=dict)
async def generate_resume(
    job_id: str,
    application_id: str = None,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate a tailored ATS-friendly resume version for a specific job."""
    job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    app = None
    if application_id:
        app = (await db.execute(
            select(Application).where(Application.id == application_id, Application.user_id == current_user.id)
        )).scalar_one_or_none()

    svc = DocumentService(db)
    result = await svc.generate_tailored_resume(current_user, job, app)
    return {"status": "completed", "job_id": job_id, **result}


@router.post("/generate-cover-letter", response_model=dict)
async def generate_cover_letter(
    job_id: str,
    application_id: str = None,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate a job-specific cover letter grounded in factual profile data."""
    job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    app = None
    if application_id:
        app = (await db.execute(
            select(Application).where(Application.id == application_id, Application.user_id == current_user.id)
        )).scalar_one_or_none()

    svc = DocumentService(db)
    result = await svc.generate_cover_letter(current_user, job, app)
    return {"job_id": job_id, "note": "Review and personalize before submitting", **result}
