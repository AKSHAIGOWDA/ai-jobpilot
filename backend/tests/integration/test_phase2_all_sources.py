"""Tests for all 30+ job source adapters and resume-driven query builder."""
from __future__ import annotations

import pytest

from app.adapters.registry import AdapterRegistry
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import CandidateProfile, CandidateSkill, Skill, User
from app.services.resume_query_service import ResumeQueryService


def test_all_30_sources_registered_with_honest_capabilities():
    caps = {c["source_name"]: c for c in AdapterRegistry.get_all_capabilities(query="Data Engineer", location="Bengaluru")}

    expected_indian = [
        "naukri", "linkedin", "indeed", "foundit", "instahyre", "cutshort",
        "hirist", "wellfound", "iimjobs", "glassdoor", "shine", "timesjobs",
    ]
    expected_intl = [
        "remoteok", "remotive", "weworkremotely", "ycombinator",
        "welcometothejungle", "dice", "builtin", "flexjobs",
    ]
    expected_ats = [
        "greenhouse", "lever", "ashby", "smartrecruiters",
        "career_page", "workday", "icims", "oracle_recruiting",
    ]

    for s in expected_indian:
        assert s in caps
        assert caps[s]["integration_status"] == "MANUAL_LINK_ONLY"
        assert caps[s]["can_search"] is False
        assert caps[s]["search_url"]

    for s in expected_intl + expected_ats:
        assert s in caps

    assert caps["remoteok"]["integration_status"] == "IMPLEMENTED"
    assert caps["remotive"]["integration_status"] == "IMPLEMENTED"
    assert caps["weworkremotely"]["integration_status"] == "IMPLEMENTED"
    assert caps["smartrecruiters"]["integration_status"] == "IMPLEMENTED"
    assert caps["greenhouse"]["integration_status"] == "IMPLEMENTED"
    assert caps["lever"]["integration_status"] == "IMPLEMENTED"
    assert caps["ashby"]["integration_status"] == "IMPLEMENTED"


@pytest.mark.asyncio
async def test_resume_query_service_expands_titles_and_skills():
    async with AsyncSessionLocal() as db:
        user = User(
            email="resumeq@example.com",
            full_name="Resume Query User",
            password_hash=hash_password("TestPass123!"),
            role="USER",
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        await db.flush()
        db.add(CandidateProfile(
            user_id=user.id,
            current_designation="Data Engineer",
            total_experience=4.5,
            preferred_locations=["Bengaluru", "Remote"],
        ))
        sk = Skill(name="BigQuery")
        db.add(sk)
        await db.flush()
        db.add(CandidateSkill(user_id=user.id, skill_id=sk.id))
        await db.commit()

        plan = await ResumeQueryService(db).build_search_plan(user.id)
        assert "Data Engineer" in plan["exact_titles"]
        assert "GCP Data Engineer" in plan["related_titles"]
        assert "BigQuery" in plan["skills"]
        assert plan["seniority"] == "Senior"
        assert len(plan["queries"]) >= 2
