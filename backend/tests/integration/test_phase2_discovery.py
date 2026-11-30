"""Phase 2 Integration Tests: Adapter Registry, Normalization, Deduplication, Discovery Runs."""
from __future__ import annotations

import pytest

from app.adapters.base import NormalizedJob
from app.adapters.registry import AdapterRegistry
from app.core.database import AsyncSessionLocal
from app.repositories.job_repository import JobSourceRepository
from app.services.job_discovery_service import JobDiscoveryService


def test_adapter_registry_and_capabilities():
    caps = {c["source_name"]: c for c in AdapterRegistry.get_all_capabilities()}
    assert "greenhouse" in caps
    assert "lever" in caps
    assert "ashby" in caps
    assert "rss_feed" in caps
    assert "manual_import" in caps

    # Restricted portals must never claim automation support or automated scraping
    for portal in ("linkedin", "naukri", "indeed", "foundit"):
        assert portal in caps
        assert caps[portal]["can_search"] is False
        assert caps[portal]["automation_supported"] is False
        assert caps[portal]["manual_only"] is True


@pytest.mark.asyncio
async def test_deduplication_and_uncertain_duplicates():
    async with AsyncSessionLocal() as db:
        source_repo = JobSourceRepository(db)
        src1 = await source_repo.upsert("greenhouse", "ats", enabled=True, automation_supported=False)
        src2 = await source_repo.upsert("lever", "ats", enabled=True, automation_supported=False)

        svc = JobDiscoveryService(db)

        job1 = NormalizedJob(
            company_name="Acme Corp",
            job_title="Senior Data Engineer",
            description="We are looking for a Senior Data Engineer with Python, GCP, BigQuery, Airflow, and SQL experience." * 3,
            location="Bengaluru",
            work_mode="hybrid",
            original_url="https://boards.greenhouse.io/acme/jobs/101",
            source_name="greenhouse",
            source_job_id="101",
        )
        assert (await svc._process_normalized_job(job1, src1.id))[0] == "new"

        # Same source_id + source_job_id -> duplicate
        assert (await svc._process_normalized_job(job1, src1.id))[0] == "duplicate"

        # Different source, same company + title + location -> duplicate
        job2 = NormalizedJob(
            company_name="Acme Corp",
            job_title="Senior Data Engineer",
            description="Same role on another board.",
            location="Bengaluru",
            original_url="https://jobs.lever.co/acme/abc-123",
            source_name="lever",
            source_job_id="abc-123",
        )
        assert (await svc._process_normalized_job(job2, src2.id))[0] == "duplicate"

        # Same company + title, different location, identical description -> duplicate (>90% similarity)
        job3 = NormalizedJob(
            company_name="Acme Corp",
            job_title="Senior Data Engineer",
            description=job1.description,
            location="Hyderabad",
            original_url="https://jobs.lever.co/acme/def-456",
            source_name="lever",
            source_job_id="def-456",
        )
        assert (await svc._process_normalized_job(job3, src2.id))[0] == "duplicate"
        await db.commit()
