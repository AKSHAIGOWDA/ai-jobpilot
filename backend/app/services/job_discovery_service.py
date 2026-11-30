"""
Job Discovery Service — orchestrates adapters, normalization, deduplication,
sync logging, and resume-driven multi-source discovery.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import NormalizedJob
from app.adapters.registry import AdapterRegistry
from app.models import (
    BackgroundTask,
    CandidateProfile,
    CandidateSkill,
    Job,
    JobDiscoveryRun,
    JobMatch,
    JobVerification,
    Resume,
    Skill,
    SourceSyncLog,
)
from app.repositories.job_repository import JobRepository, JobSourceRepository


class JobDiscoveryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.job_repo = JobRepository(db)
        self.source_repo = JobSourceRepository(db)

    async def run_discovery_for_user(
        self,
        user_id: str,
        search_params: dict,
        trigger_type: str = "manual",
    ) -> dict:
        """
        Run job discovery across all enabled, searchable sources.
        Tracks execution in job_discovery_runs, source_sync_logs, and background_tasks.
        """
        now = datetime.now(timezone.utc)
        run_record = JobDiscoveryRun(
            user_id=user_id,
            trigger_type=trigger_type,
            status="running",
            queries_used=[search_params.get("query")] if search_params.get("query") else [],
            started_at=now,
        )
        self.db.add(run_record)

        task_record = BackgroundTask(
            user_id=user_id,
            task_type="job_discovery",
            status="running",
            attempts=1,
            started_at=now,
            metadata={"search_params": search_params},
        )
        self.db.add(task_record)
        await self.db.flush()

        sources = await self.source_repo.get_all_enabled()
        requested_sources = search_params.get("sources")
        if requested_sources:
            sources = [s for s in sources if s.name in requested_sources]

        new_jobs = 0
        new_job_ids: list[str] = []
        duplicates = 0
        uncertain_duplicates = 0
        errors = []
        sources_checked = []

        for source in sources:
            adapter = AdapterRegistry.get(source.name, source.configuration or {})
            if adapter is None:
                continue
            caps = adapter.check_source_capabilities()
            if not caps.can_search:
                continue
            sources_checked.append(source.name)
            t0 = time.monotonic()
            src_new = 0
            src_dups = 0
            src_fetched = 0
            try:
                jobs = await adapter.search_jobs(search_params)
                src_fetched = len(jobs)
                for norm_job in jobs:
                    outcome, job_id = await self._process_normalized_job(norm_job, source.id)
                    if outcome == "new":
                        new_jobs += 1
                        src_new += 1
                        if job_id:
                            new_job_ids.append(job_id)
                    elif outcome == "duplicate":
                        duplicates += 1
                        src_dups += 1
                    elif outcome == "uncertain_duplicate":
                        uncertain_duplicates += 1
                        if job_id:
                            new_job_ids.append(job_id)

                source.last_synced_at = datetime.now(timezone.utc)
                source.jobs_discovered_count = (source.jobs_discovered_count or 0) + src_new
                self.db.add(
                    SourceSyncLog(
                        source_id=source.id,
                        discovery_run_id=run_record.id,
                        status="success",
                        jobs_fetched=src_fetched,
                        new_jobs=src_new,
                        duplicates=src_dups,
                        duration_ms=int((time.monotonic() - t0) * 1000),
                    )
                )
            except Exception as exc:
                err_str = str(exc)
                errors.append({"source": source.name, "error": err_str})
                self.db.add(
                    SourceSyncLog(
                        source_id=source.id,
                        discovery_run_id=run_record.id,
                        status="error",
                        error_message=err_str[:1000],
                        duration_ms=int((time.monotonic() - t0) * 1000),
                    )
                )

        finished_at = datetime.now(timezone.utc)
        final_status = "completed" if not errors else "completed_with_errors"

        run_record.status = final_status
        run_record.sources_checked = sources_checked
        run_record.new_jobs_count = new_jobs
        run_record.duplicates_count = duplicates
        run_record.error_count = len(errors)
        run_record.completed_at = finished_at

        task_record.status = final_status
        task_record.completed_at = finished_at
        if errors:
            task_record.error_message = "; ".join(f"{e['source']}: {e['error']}" for e in errors)
        task_record.metadata = {
            "search_params": search_params,
            "sources_checked": sources_checked,
            "new_jobs": new_jobs,
            "duplicates": duplicates,
            "uncertain_duplicates": uncertain_duplicates,
            "errors": errors,
        }
        await self.db.commit()

        return {
            "task_id": task_record.id,
            "discovery_run_id": run_record.id,
            "sources_checked": sources_checked,
            "new_jobs": new_jobs,
            "new_job_ids": new_job_ids,
            "duplicates": duplicates,
            "uncertain_duplicates": uncertain_duplicates,
            "errors": errors,
        }

    async def run_resume_driven_discovery(self, user_id: str) -> dict:
        """
        Generate queries from the user's profile/resume, run multi-source discovery,
        and auto-verify + score newly discovered jobs.
        """
        from app.services.matching_service import MatchingService
        from app.services.resume_query_service import ResumeQueryService
        from app.services.verification_service import VerificationService

        plan = await ResumeQueryService(self.db).build_search_plan(user_id)
        total_new = 0
        total_dups = 0
        all_new_ids: list[str] = []
        sources_checked: set[str] = set()

        for q in plan["queries"][:3]:
            res = await self.run_discovery_for_user(
                user_id,
                {"query": q},
                trigger_type="resume_driven",
            )
            total_new += res["new_jobs"]
            total_dups += res["duplicates"]
            all_new_ids.extend(res.get("new_job_ids", []))
            sources_checked.update(res.get("sources_checked", []))

        # Auto-verify and score newly discovered jobs for this user
        if all_new_ids:
            cp = (await self.db.execute(
                select(CandidateProfile).where(CandidateProfile.user_id == user_id)
            )).scalar_one_or_none()
            sk_rows = (await self.db.execute(
                select(Skill.name)
                .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
                .where(CandidateSkill.user_id == user_id)
            )).all()
            skills = [r[0] for r in sk_rows]
            master_resume_id = (await self.db.execute(
                select(Resume.id).where(
                    Resume.user_id == user_id, Resume.is_master == True, Resume.deleted_at.is_(None)
                )
            )).scalar_one_or_none()

            v_svc = VerificationService()
            m_svc = MatchingService()

            for jid in all_new_ids[:50]:
                job = await self.job_repo.get_by_id(jid)
                if not job:
                    continue
                v_res = await v_svc.verify_job(job)
                self.db.add(
                    JobVerification(
                        job_id=jid,
                        user_id=user_id,
                        score=v_res["score"],
                        status=v_res["status"],
                        evidence=v_res.get("evidence"),
                        warning_flags=v_res.get("warning_flags"),
                        missing_evidence=v_res.get("missing_evidence"),
                        checked_at=datetime.now(timezone.utc),
                        verification_method=v_res.get("verification_method", "automated"),
                    )
                )
                m_res = await m_svc.score_job(job, cp, skills, master_resume_id=master_resume_id)
                self.db.add(
                    JobMatch(
                        user_id=user_id,
                        job_id=jid,
                        score=m_res["score"],
                        matching_skills=m_res["matching_skills"],
                        missing_skills=m_res["missing_skills"],
                        explanation=m_res["explanation"],
                        recommendation=m_res["recommendation"],
                    )
                )
            await self.db.commit()

        return {
            "search_plan": plan,
            "sources_checked": sorted(sources_checked),
            "new_jobs": total_new,
            "duplicates": total_dups,
        }

    async def import_from_url(self, url: str) -> Optional[Job]:
        existing = await self.job_repo.get_by_url(url)
        if existing:
            return existing

        norm_job: Optional[NormalizedJob] = None
        source_name = "manual_import"
        for candidate_name in ("greenhouse", "lever", "ashby"):
            adapter = AdapterRegistry.get(candidate_name)
            if adapter and adapter.validate_job_url(url):
                norm_job = await adapter.fetch_job_details(url)
                if norm_job:
                    source_name = candidate_name
                    break

        if not norm_job:
            manual_adapter = AdapterRegistry.get("manual_import")
            if manual_adapter:
                norm_job = await manual_adapter.fetch_job_details(url)

        if not norm_job:
            return None

        source = await self.source_repo.upsert(
            source_name,
            "ats" if source_name != "manual_import" else "manual",
            base_url=None,
            enabled=True,
            automation_supported=False,
        )
        await self._process_normalized_job(norm_job, source.id)
        await self.db.commit()
        return await self.job_repo.get_by_url(url)

    async def _process_normalized_job(self, norm_job: NormalizedJob, source_id: str) -> tuple[str, Optional[str]]:
        """Deduplicate and store a normalized job. Returns (outcome, job_id)."""
        if norm_job.source_job_id:
            existing_listing = await self.job_repo.get_listing_by_source(source_id, norm_job.source_job_id)
            if existing_listing:
                await self.job_repo.touch_source_listing(existing_listing)
                return "duplicate", existing_listing.job_id

        existing = None
        if norm_job.original_url:
            existing = await self.job_repo.get_by_url(norm_job.original_url)
        if not existing and norm_job.application_url:
            existing = await self.job_repo.get_by_url(norm_job.application_url)

        if not existing:
            existing = await self.job_repo.find_duplicate(
                norm_job.company_name,
                norm_job.job_title,
                norm_job.location or "",
            )

        if existing:
            await self.job_repo.add_source_listing(
                job_id=existing.id,
                source_id=source_id,
                source_job_id=norm_job.source_job_id or "",
                source_url=norm_job.original_url or "",
                raw_data=norm_job.raw_data or {},
            )
            return "duplicate", existing.id

        similar_candidates = await self.job_repo.find_similar_by_company_and_title(
            norm_job.company_name, norm_job.job_title
        )
        uncertain_match_id = None
        if similar_candidates and norm_job.description:
            for cand in similar_candidates:
                if cand.description:
                    ratio = SequenceMatcher(
                        None,
                        norm_job.description[:1500].lower(),
                        cand.description[:1500].lower(),
                    ).ratio()
                    if ratio >= 0.90:
                        await self.job_repo.add_source_listing(
                            job_id=cand.id,
                            source_id=source_id,
                            source_job_id=norm_job.source_job_id or "",
                            source_url=norm_job.original_url or "",
                            raw_data=norm_job.raw_data or {},
                        )
                        return "duplicate", cand.id
                    elif ratio >= 0.70:
                        uncertain_match_id = cand.id

        job = await self.job_repo.create(
            company_name=norm_job.company_name,
            job_title=norm_job.job_title,
            description=norm_job.description,
            location=norm_job.location,
            work_mode=norm_job.work_mode,
            min_experience=norm_job.min_experience,
            max_experience=norm_job.max_experience,
            min_salary=norm_job.min_salary,
            max_salary=norm_job.max_salary,
            currency=norm_job.currency or "INR",
            original_url=norm_job.original_url,
            application_url=norm_job.application_url,
            posted_at=norm_job.posted_at,
            expires_at=norm_job.expires_at,
            required_skills=norm_job.required_skills,
            preferred_skills=norm_job.preferred_skills,
            employment_type=norm_job.employment_type,
            company_website=norm_job.company_website,
            status="active",
        )

        raw = dict(norm_job.raw_data or {})
        if uncertain_match_id:
            raw["possible_duplicate_of"] = uncertain_match_id

        await self.job_repo.add_source_listing(
            job_id=job.id,
            source_id=source_id,
            source_job_id=norm_job.source_job_id or "",
            source_url=norm_job.original_url or "",
            raw_data=raw,
        )
        return ("uncertain_duplicate" if uncertain_match_id else "new"), job.id
