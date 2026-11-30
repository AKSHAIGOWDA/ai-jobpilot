"""
Resume-Driven Query Generator.

Extracts exact titles, related roles, technical skills, seniority, and
project/skill-based search queries from a candidate's profile and resume.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    CandidateProfile,
    CandidateSkill,
    EmploymentHistory,
    Resume,
    Skill,
)

RELATED_TITLE_MAP: dict[str, list[str]] = {
    "data engineer": ["GCP Data Engineer", "Analytics Engineer", "ETL Engineer", "Big Data Engineer", "Data Platform Engineer"],
    "software engineer": ["Backend Engineer", "Python Developer", "Full Stack Engineer", "Platform Engineer"],
    "backend engineer": ["Software Engineer", "API Engineer", "Python Developer", "Distributed Systems Engineer"],
    "frontend engineer": ["React Developer", "Next.js Developer", "UI Engineer", "Full Stack Engineer"],
    "full stack": ["Software Engineer", "Backend Engineer", "Frontend Engineer", "Product Engineer"],
    "ai engineer": ["ML Engineer", "LLM Engineer", "Applied AI Engineer", "GenAI Engineer"],
    "machine learning": ["AI Engineer", "Data Scientist", "MLOps Engineer", "Applied Scientist"],
    "devops": ["Site Reliability Engineer", "Platform Engineer", "Cloud Engineer", "Infrastructure Engineer"],
    "product manager": ["Technical Product Manager", "Associate Product Manager", "Product Owner"],
}


class ResumeQueryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def build_search_plan(self, user_id: str) -> dict:
        profile = (await self.db.execute(
            select(CandidateProfile).where(CandidateProfile.user_id == user_id)
        )).scalar_one_or_none()

        skills_rows = (await self.db.execute(
            select(Skill.name)
            .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
            .where(CandidateSkill.user_id == user_id)
        )).all()
        skills = [r[0] for r in skills_rows]

        emp_rows = (await self.db.execute(
            select(EmploymentHistory)
            .where(EmploymentHistory.user_id == user_id)
            .order_by(EmploymentHistory.start_date.desc())
        )).scalars().all()

        resume = (await self.db.execute(
            select(Resume)
            .where(Resume.user_id == user_id, Resume.deleted_at.is_(None))
            .order_by(Resume.is_master.desc(), Resume.created_at.desc())
        )).scalars().first()

        # Merge parsed resume skills if available
        if resume and isinstance(resume.parsed_content, dict):
            for s in resume.parsed_content.get("skills") or []:
                if s not in skills:
                    skills.append(s)

        # 1. Exact titles
        exact_titles: list[str] = []
        if profile and profile.current_designation:
            exact_titles.append(profile.current_designation.strip())
        for emp in emp_rows:
            if emp.designation and emp.designation.strip() not in exact_titles:
                exact_titles.append(emp.designation.strip())

        # 2. Related titles
        related_titles: list[str] = []
        for t in exact_titles:
            t_low = t.lower()
            for key, alts in RELATED_TITLE_MAP.items():
                if key in t_low:
                    for alt in alts:
                        if alt not in exact_titles and alt not in related_titles:
                            related_titles.append(alt)

        # 3. Seniority
        exp = float(profile.total_experience) if (profile and profile.total_experience is not None) else 0.0
        if exp >= 7:
            seniority = "Staff / Lead"
        elif exp >= 4:
            seniority = "Senior"
        elif exp >= 2:
            seniority = "Mid-Level"
        else:
            seniority = "Entry / Junior"

        # 4. Build concise search queries (exact + related + top skills)
        queries: list[str] = []
        for t in exact_titles[:2]:
            queries.append(t)
        for rt in related_titles[:2]:
            queries.append(rt)
        if skills:
            queries.append(" ".join(skills[:2]))
        if not queries:
            queries = ["Engineer"]

        preferred_locations = (profile.preferred_locations if profile else None) or []

        return {
            "exact_titles": exact_titles,
            "related_titles": related_titles,
            "skills": skills[:20],
            "experience_years": exp,
            "seniority": seniority,
            "queries": list(dict.fromkeys(queries))[:4],
            "preferred_locations": preferred_locations,
        }
