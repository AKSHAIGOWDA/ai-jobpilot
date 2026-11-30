"""Jobs router."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_super_admin
from app.models import JobMatch, JobVerification, SavedJob
from app.repositories.job_repository import JobRepository, JobSourceRepository
from app.schemas.jobs import (
    JobImportRequest,
    JobResponse,
    JobSearchRequest,
    MatchResponse,
    VerificationResponse,
)
from app.services.job_discovery_service import JobDiscoveryService

router = APIRouter()


async def _enrich_jobs(db: AsyncSession, jobs: list, user_id: str) -> list[dict]:
    if not jobs:
        return []
    from app.models import JobSource, JobSourceListing
    job_ids = [j.id for j in jobs]

    # Source listings
    src_rows = (await db.execute(
        select(JobSourceListing, JobSource)
        .join(JobSource, JobSourceListing.source_id == JobSource.id)
        .where(JobSourceListing.job_id.in_(job_ids))
    )).all()
    sources_map: dict[str, list[dict]] = {jid: [] for jid in job_ids}
    for listing, src in src_rows:
        sources_map[listing.job_id].append({
            "source_name": src.display_name or src.name,
            "source_key": src.name,
            "source_url": listing.source_url,
            "last_seen_at": listing.last_seen_at,
        })

    # User matches
    m_rows = (await db.execute(
        select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id.in_(job_ids))
    )).scalars().all()
    match_map = {m.job_id: m for m in m_rows}

    # User verifications
    v_rows = (await db.execute(
        select(JobVerification)
        .where(JobVerification.user_id == user_id, JobVerification.job_id.in_(job_ids))
        .order_by(JobVerification.checked_at.desc())
    )).scalars().all()
    ver_map: dict[str, JobVerification] = {}
    for v in v_rows:
        if v.job_id not in ver_map:
            ver_map[v.job_id] = v

    enriched = []
    for j in jobs:
        data = JobResponse.model_validate(j).model_dump()
        data["sources"] = sources_map.get(j.id, [])
        m = match_map.get(j.id)
        data["match_score"] = float(m.score) if m else None
        data["match_recommendation"] = m.recommendation if m else None
        v = ver_map.get(j.id)
        data["verification_status"] = v.status if v else None
        data["verification_score"] = v.score if v else None
        enriched.append(data)
    return enriched


@router.post("/search", response_model=dict)
async def search_jobs(
    params: JobSearchRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = JobRepository(db)
    jobs, total = await repo.search(
        query=params.query,
        location=params.location,
        min_exp=params.min_experience,
        max_exp=params.max_experience,
        work_mode=params.work_mode,
        page=params.page,
        per_page=params.per_page,
    )
    return {
        "items": await _enrich_jobs(db, jobs, current_user.id),
        "total": total,
        "page": params.page,
        "per_page": params.per_page,
    }


@router.get("", response_model=dict)
async def list_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = JobRepository(db)
    jobs, total = await repo.search(page=page, per_page=per_page)
    return {"items": await _enrich_jobs(db, jobs, current_user.id), "total": total}


@router.get("/sources", response_model=list[dict])
async def list_sources(
    query: str = Query(""),
    location: str = Query(""),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.adapters.registry import AdapterRegistry
    from app.models import JobSource, SourceSyncLog

    all_rows = (await db.execute(select(JobSource))).scalars().all()
    db_sources = {s.name: s for s in all_rows}

    # Fetch recent errors per source
    err_rows = (await db.execute(
        select(SourceSyncLog)
        .where(SourceSyncLog.status == "error")
        .order_by(SourceSyncLog.created_at.desc())
        .limit(100)
    )).scalars().all()
    errors_by_source: dict[str, list[dict]] = {}
    for err in err_rows:
        errors_by_source.setdefault(err.source_id, []).append({
            "message": err.error_message,
            "created_at": err.created_at,
        })

    caps = AdapterRegistry.get_all_capabilities(query=query, location=location)
    known_names = {c["source_name"] for c in caps}

    for c in caps:
        db_src = db_sources.get(c["source_name"])
        c["id"] = db_src.id if db_src else None
        c["enabled"] = db_src.enabled if db_src else False
        c["configuration"] = db_src.configuration if db_src else {}
        c["last_synced_at"] = db_src.last_synced_at if db_src else None
        c["jobs_discovered_count"] = db_src.jobs_discovered_count if db_src else 0
        c["recent_errors"] = errors_by_source.get(db_src.id, [])[:3] if db_src else []

    # Include any custom admin-added sources not in static registry
    for name, db_src in db_sources.items():
        if name not in known_names:
            caps.append({
                "source_name": name,
                "display_name": db_src.display_name or name,
                "base_url": db_src.base_url or "",
                "category": db_src.category,
                "integration_status": db_src.integration_status,
                "access_method": db_src.access_method,
                "can_search": db_src.access_method in ("rss_feed", "public_html", "public_api"),
                "automation_supported": db_src.automation_supported,
                "manual_only": db_src.integration_status == "MANUAL_LINK_ONLY",
                "id": db_src.id,
                "enabled": db_src.enabled,
                "configuration": db_src.configuration or {},
                "last_synced_at": db_src.last_synced_at,
                "jobs_discovered_count": db_src.jobs_discovered_count,
                "recent_errors": errors_by_source.get(db_src.id, [])[:3],
                "search_url": db_src.base_url,
            })
    return caps


@router.post("/sources", response_model=dict, status_code=status.HTTP_201_CREATED)
async def add_custom_source(
    payload: dict,
    current_user=Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """Allow Super Admin to add a new RSS, career-page, or ATS source without code changes."""
    from app.models import JobSource
    name = (payload.get("name") or "").strip().lower().replace(" ", "_")
    if not name:
        raise HTTPException(status_code=400, detail="Source name is required")
    repo = JobSourceRepository(db)
    if await repo.get_by_name(name):
        raise HTTPException(status_code=409, detail="Source with this name already exists")

    source = JobSource(
        name=name,
        display_name=payload.get("display_name") or payload.get("name"),
        category=payload.get("category") or "career_page",
        source_type=payload.get("source_type") or "career_page",
        base_url=payload.get("base_url"),
        enabled=bool(payload.get("enabled", True)),
        automation_supported=False,
        integration_status=payload.get("integration_status") or "IMPLEMENTED",
        access_method=payload.get("access_method") or "public_html",
        configuration=payload.get("configuration") or {},
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    return {"id": source.id, "source_name": source.name, "enabled": source.enabled}


@router.post("/discover-from-resume", response_model=dict)
async def discover_from_resume(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run resume-driven multi-source discovery + auto-verification + matching."""
    svc = JobDiscoveryService(db)
    return await svc.run_resume_driven_discovery(current_user.id)


@router.put("/sources/{source_name}/config", response_model=dict)
async def update_source_config(
    source_name: str,
    payload: dict,
    current_user=Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.adapters.registry import AdapterRegistry
    if source_name not in AdapterRegistry.list_names():
        raise HTTPException(status_code=404, detail="Unknown job source")

    repo = JobSourceRepository(db)
    existing = await repo.get_by_name(source_name)
    enabled = payload.get("enabled")
    config = payload.get("configuration")

    if existing:
        if enabled is not None:
            existing.enabled = bool(enabled)
        if config is not None:
            existing.configuration = config
        await db.commit()
        await db.refresh(existing)
        return {
            "source_name": existing.name,
            "enabled": existing.enabled,
            "configuration": existing.configuration,
        }

    created = await repo.upsert(
        source_name,
        "ats",
        enabled=bool(enabled) if enabled is not None else True,
        configuration=config or {},
    )
    await db.commit()
    return {
        "source_name": created.name,
        "enabled": created.enabled,
        "configuration": created.configuration,
    }


@router.post("/discover", response_model=dict)
async def run_discovery(
    params: JobSearchRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    svc = JobDiscoveryService(db)
    return await svc.run_discovery_for_user(
        current_user.id,
        params.model_dump(exclude_none=True),
    )


@router.get("/discovery-runs", response_model=list[dict])
async def list_discovery_runs(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    from app.models import BackgroundTask
    result = await db.execute(
        select(BackgroundTask)
        .where(
            BackgroundTask.user_id == current_user.id,
            BackgroundTask.task_type == "job_discovery",
        )
        .order_by(BackgroundTask.created_at.desc())
        .limit(25)
    )
    runs = result.scalars().all()
    return [
        {
            "id": r.id,
            "status": r.status,
            "started_at": r.started_at,
            "completed_at": r.completed_at,
            "error_message": r.error_message,
            "metadata": r.metadata,
        }
        for r in runs
    ]


@router.get("/saved", response_model=list[dict])
async def list_saved_jobs(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    from app.models import Job
    result = await db.execute(
        select(SavedJob, Job)
        .join(Job, SavedJob.job_id == Job.id)
        .where(SavedJob.user_id == current_user.id, SavedJob.is_ignored == False)
        .order_by(SavedJob.saved_at.desc())
    )
    return [
        {
            "job": JobResponse.model_validate(job),
            "is_shortlisted": saved.is_shortlisted,
            "saved_at": saved.saved_at,
        }
        for saved, job in result.all()
    ]


@router.post("/{job_id}/shortlist", response_model=dict)
async def shortlist_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    saved = result.scalar_one_or_none()
    if saved:
        saved.is_shortlisted = True
        saved.is_ignored = False
    else:
        saved = SavedJob(
            user_id=current_user.id,
            job_id=job_id,
            saved_at=datetime.now(timezone.utc),
            is_shortlisted=True,
        )
        db.add(saved)
    await db.commit()
    return {"message": "Job shortlisted"}


@router.post("/{job_id}/ignore", response_model=dict)
async def ignore_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    saved = result.scalar_one_or_none()
    if saved:
        saved.is_ignored = True
        saved.is_shortlisted = False
    else:
        saved = SavedJob(
            user_id=current_user.id,
            job_id=job_id,
            saved_at=datetime.now(timezone.utc),
            is_ignored=True,
        )
        db.add(saved)
    await db.commit()
    return {"message": "Job ignored"}


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = JobRepository(db)
    job = await repo.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse.model_validate(job)


@router.post("/import-url", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def import_job_url(
    data: JobImportRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    svc = JobDiscoveryService(db)
    job = await svc.import_from_url(data.url)
    if not job:
        raise HTTPException(status_code=422, detail="Could not extract job information from this URL")
    return JobResponse.model_validate(job)


@router.post("/{job_id}/save", response_model=dict)
async def save_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    existing = result.scalar_one_or_none()
    if existing:
        return {"message": "Already saved"}
    saved = SavedJob(user_id=current_user.id, job_id=job_id, saved_at=datetime.now(timezone.utc))
    db.add(saved)
    await db.commit()
    return {"message": "Job saved"}


@router.delete("/{job_id}/save", response_model=dict)
async def unsave_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    saved = result.scalar_one_or_none()
    if saved:
        await db.delete(saved)
        await db.commit()
    return {"message": "Job removed from saved"}


@router.post("/{job_id}/verify", response_model=VerificationResponse, status_code=status.HTTP_201_CREATED)
async def verify_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = JobRepository(db)
    job = await repo.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    from app.services.verification_service import VerificationService
    svc = VerificationService()
    result = await svc.verify_job(job)

    verification = JobVerification(
        job_id=job_id,
        user_id=current_user.id,
        score=result["score"],
        status=result["status"],
        evidence=result.get("evidence"),
        warning_flags=result.get("warning_flags"),
        missing_evidence=result.get("missing_evidence"),
        checked_at=datetime.now(timezone.utc),
        verification_method=result.get("verification_method", "automated"),
    )
    db.add(verification)
    await db.commit()
    await db.refresh(verification)
    return VerificationResponse.model_validate(verification)


@router.get("/{job_id}/verification", response_model=VerificationResponse)
async def get_verification(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(JobVerification)
        .where(JobVerification.job_id == job_id, JobVerification.user_id == current_user.id)
        .order_by(JobVerification.checked_at.desc())
    )
    v = result.scalars().first()
    if not v:
        raise HTTPException(status_code=404, detail="No verification found for this job")
    return VerificationResponse.model_validate(v)


@router.post("/{job_id}/match", response_model=MatchResponse, status_code=status.HTTP_201_CREATED)
async def match_job(job_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = JobRepository(db)
    job = await repo.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    from app.models import CandidateProfile, CandidateSkill, Resume, Skill
    cp_result = await db.execute(select(CandidateProfile).where(CandidateProfile.user_id == current_user.id))
    cp = cp_result.scalar_one_or_none()

    sk_result = await db.execute(
        select(Skill.name)
        .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
        .where(CandidateSkill.user_id == current_user.id)
    )
    skills = [row[0] for row in sk_result.all()]

    res_result = await db.execute(
        select(Resume.id).where(Resume.user_id == current_user.id, Resume.is_master == True, Resume.deleted_at.is_(None))
    )
    master_resume_id = res_result.scalar_one_or_none()

    from app.services.matching_service import MatchingService
    svc = MatchingService()
    result = await svc.score_job(job, cp, skills, master_resume_id=master_resume_id)

    # Upsert match record
    existing_result = await db.execute(
        select(JobMatch).where(JobMatch.user_id == current_user.id, JobMatch.job_id == job_id)
    )
    match = existing_result.scalar_one_or_none()
    if match:
        match.score = result["score"]
        match.matching_skills = result["matching_skills"]
        match.missing_skills = result["missing_skills"]
        match.explanation = result["explanation"]
        match.recommendation = result["recommendation"]
    else:
        match = JobMatch(
            user_id=current_user.id,
            job_id=job_id,
            score=result["score"],
            matching_skills=result["matching_skills"],
            missing_skills=result["missing_skills"],
            explanation=result["explanation"],
            recommendation=result["recommendation"],
        )
        db.add(match)
    await db.commit()
    await db.refresh(match)
    return MatchResponse.model_validate(match)
