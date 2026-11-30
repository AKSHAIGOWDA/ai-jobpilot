"""Profile router."""
from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import CandidateProfile, Resume
from app.schemas.profile import CandidateProfileResponse, CandidateProfileUpdate, ResumeResponse

router = APIRouter()

ALLOWED_RESUME_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/msword": "doc",
}


@router.get("", response_model=CandidateProfileResponse)
async def get_profile(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return CandidateProfileResponse.model_validate(profile)


@router.put("", response_model=CandidateProfileResponse)
async def update_profile(
    data: CandidateProfileUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return CandidateProfileResponse.model_validate(profile)


@router.post("/resumes", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    is_master: bool = False,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Validate file type
    content_type = file.content_type or ""
    if content_type not in ALLOWED_RESUME_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are accepted")

    # Check file size
    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File too large. Maximum size is {settings.MAX_UPLOAD_SIZE_MB}MB")

    # Save file
    storage_dir = os.path.join(settings.FILE_STORAGE_PATH, "resumes", current_user.id)
    os.makedirs(storage_dir, exist_ok=True)
    import uuid
    safe_name = f"{uuid.uuid4()}.{ALLOWED_RESUME_TYPES[content_type]}"
    file_path = os.path.join(storage_dir, safe_name)
    with open(file_path, "wb") as f:
        f.write(content)

    # If marking as master, unset existing master
    if is_master:
        await db.execute(
            update(Resume)
            .where(Resume.user_id == current_user.id, Resume.is_master == True)
            .values(is_master=False)
        )

    resume = Resume(
        user_id=current_user.id,
        filename=file.filename or safe_name,
        storage_path=file_path,
        file_type=ALLOWED_RESUME_TYPES[content_type],
        is_master=is_master,
        parse_status="pending",
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    # Queue async parsing (Phase 3)
    # TODO: celery_task.parse_resume.delay(resume.id)

    return ResumeResponse.model_validate(resume)


@router.get("/resumes", response_model=list[ResumeResponse])
async def list_resumes(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Resume).where(Resume.user_id == current_user.id, Resume.deleted_at.is_(None))
    )
    return [ResumeResponse.model_validate(r) for r in result.scalars().all()]


@router.delete("/resumes/{resume_id}", response_model=dict)
async def delete_resume(resume_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == current_user.id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    from datetime import datetime, timezone
    resume.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    return {"message": "Resume deleted"}


@router.post("/resumes/{resume_id}/parse", response_model=dict)
async def parse_resume(resume_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == current_user.id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    # Parse synchronously for now (Phase 3: move to Celery)
    try:
        parsed = await _parse_resume_file(resume.storage_path, resume.file_type)
        resume.parsed_content = parsed
        resume.parse_status = "completed"
    except Exception as e:
        resume.parse_status = "failed"
        raise HTTPException(status_code=500, detail=f"Parse failed: {e}")
    await db.commit()
    return {"status": "completed", "parsed_fields": list(parsed.keys())}


async def _parse_resume_file(path: str, file_type: str) -> dict:
    if file_type == "pdf":
        return await _parse_pdf(path)
    elif file_type in ("docx", "doc"):
        return await _parse_docx(path)
    raise ValueError(f"Unsupported file type: {file_type}")


async def _parse_pdf(path: str) -> dict:
    import fitz  # PyMuPDF
    text = ""
    with fitz.open(path) as doc:
        for page in doc:
            text += page.get_text()
    return _extract_resume_fields(text)


async def _parse_docx(path: str) -> dict:
    from docx import Document
    doc = Document(path)
    text = "\n".join(p.text for p in doc.paragraphs)
    return _extract_resume_fields(text)


def _extract_resume_fields(text: str) -> dict:
    from app.adapters.greenhouse import _extract_skills_from_text
    return {
        "raw_text": text[:10000],
        "skills": _extract_skills_from_text(text),
        "character_count": len(text),
    }
