"""Phase 3 Tests: Job Verification Engine and Explainable Matching Engine."""
from __future__ import annotations

import pytest

from app.models import CandidateProfile, Job
from app.services.matching_service import MatchingService
from app.services.verification_service import VerificationService


@pytest.mark.asyncio
async def test_verification_service_legit_vs_fraud():
    svc = VerificationService()

    legit_job = Job(
        company_name="Acme Cloud",
        job_title="GCP Data Engineer",
        description="Looking for a GCP Data Engineer with Python, BigQuery, and Airflow experience.",
        original_url="https://boards.greenhouse.io/acmecloud/jobs/12345",
        application_url="https://boards.greenhouse.io/acmecloud/jobs/12345",
        company_website="https://acmecloud.io",
        recruiter_info={"email": "talent@acmecloud.io"},
    )
    legit_res = await svc.verify_job(legit_job)
    assert legit_res["score"] >= 80
    assert legit_res["status"] == "VERIFIED"
    assert legit_res["warning_flags"] == []

    fraud_job = Job(
        company_name="QuickCash Jobs",
        job_title="Data Entry Work From Home",
        description="Urgent hiring! Pay registration fee of 500 INR and send your bank details via WhatsApp only.",
        original_url="http://bit.ly/fakejob",
        application_url="http://bit.ly/fakejob",
        recruiter_info={"email": "hr.quickcash@gmail.com"},
    )
    fraud_res = await svc.verify_job(fraud_job)
    assert fraud_res["score"] < 40
    assert fraud_res["status"] == "SUSPICIOUS"
    assert len(fraud_res["warning_flags"]) >= 3


@pytest.mark.asyncio
async def test_matching_service_weighted_scoring():
    svc = MatchingService()
    job = Job(
        company_name="DataCorp",
        job_title="Senior Data Engineer",
        description="Build ETL pipelines in Python, SQL, GCP, and Airflow.",
        location="Bengaluru",
        work_mode="hybrid",
        min_experience=3.0,
        max_experience=6.0,
        max_salary=3000000,
        required_skills=["Python", "SQL", "GCP", "Airflow", "Terraform"],
    )
    profile = CandidateProfile(
        user_id="u1",
        total_experience=4.0,
        current_designation="Data Engineer",
        summary="Data Engineer experienced in Python, SQL, GCP, and Airflow pipelines.",
        expected_salary=2500000,
        preferred_locations=["Bengaluru", "Remote"],
        preferred_work_mode=["hybrid", "remote"],
    )
    res = await svc.score_job(job, profile, ["Python", "SQL", "GCP", "Airflow"])
    assert res["score"] >= 80
    assert res["recommendation"] in ("STRONG_MATCH", "GOOD_MATCH")
    assert "terraform" in res["missing_skills"]
    assert "python" in res["matching_skills"]
