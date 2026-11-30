"""
Document Generation Service (Resume Tailoring & Cover Letters).

Strictly preserves factual accuracy: never fabricates employment history,
certifications, skills, or dates.
"""
from __future__ import annotations

import os
import uuid
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.integrations.ai_service import get_ai_service
from app.models import (
    Application,
    ApplicationDocument,
    CandidateProfile,
    CandidateSkill,
    Education,
    EmploymentHistory,
    Job,
    Skill,
    User,
)


class DocumentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def generate_tailored_resume(
        self,
        user: User,
        job: Job,
        application: Optional[Application] = None,
    ) -> dict:
        profile_data = await self._load_factual_profile(user)
        ai = get_ai_service()

        tailored_summary = await ai.tailor_resume_summary(
            {"job_title": job.job_title, "required_skills": job.required_skills or []},
            profile_data,
        )

        # Prioritize matching skills first without adding any unverified skills
        req_lower = {s.lower() for s in (job.required_skills or [])}
        sorted_skills = sorted(
            profile_data["skills"],
            key=lambda s: (0 if s.lower() in req_lower else 1, s.lower()),
        )

        # Render ATS-friendly DOCX
        storage_dir = os.path.join(settings.FILE_STORAGE_PATH, "generated", user.id)
        os.makedirs(storage_dir, exist_ok=True)
        filename = f"resume_{job.id[:8]}_{uuid.uuid4().hex[:6]}.docx"
        file_path = os.path.join(storage_dir, filename)

        self._write_resume_docx(file_path, user, profile_data, tailored_summary, sorted_skills)

        doc_record = None
        if application:
            version = await self._next_version(application.id, "tailored_resume")
            doc_record = ApplicationDocument(
                application_id=application.id,
                document_type="tailored_resume",
                storage_path=file_path,
                version=version,
                approved_by_user=False,
                generated_by=settings.AI_PROVIDER,
            )
            self.db.add(doc_record)
            await self.db.commit()
            await self.db.refresh(doc_record)

        return {
            "document_id": doc_record.id if doc_record else None,
            "storage_path": file_path,
            "tailored_summary": tailored_summary,
            "skills_ordered": sorted_skills,
        }

    async def generate_cover_letter(
        self,
        user: User,
        job: Job,
        application: Optional[Application] = None,
    ) -> dict:
        profile_data = await self._load_factual_profile(user)
        ai = get_ai_service()
        letter_text = await ai.generate_cover_letter(
            {
                "job_title": job.job_title,
                "company_name": job.company_name,
                "required_skills": job.required_skills or [],
            },
            profile_data,
            profile_data.get("summary", ""),
        )

        storage_dir = os.path.join(settings.FILE_STORAGE_PATH, "generated", user.id)
        os.makedirs(storage_dir, exist_ok=True)
        filename = f"cover_letter_{job.id[:8]}_{uuid.uuid4().hex[:6]}.txt"
        file_path = os.path.join(storage_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(letter_text)

        doc_record = None
        if application:
            version = await self._next_version(application.id, "cover_letter")
            doc_record = ApplicationDocument(
                application_id=application.id,
                document_type="cover_letter",
                storage_path=file_path,
                version=version,
                approved_by_user=False,
                generated_by=settings.AI_PROVIDER,
            )
            self.db.add(doc_record)
            await self.db.commit()
            await self.db.refresh(doc_record)

        return {
            "document_id": doc_record.id if doc_record else None,
            "cover_letter": letter_text,
            "storage_path": file_path,
        }

    async def _load_factual_profile(self, user: User) -> dict:
        cp = (await self.db.execute(
            select(CandidateProfile).where(CandidateProfile.user_id == user.id)
        )).scalar_one_or_none()

        skills_rows = (await self.db.execute(
            select(Skill.name)
            .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
            .where(CandidateSkill.user_id == user.id)
        )).all()
        skills = [r[0] for r in skills_rows]

        emp_rows = (await self.db.execute(
            select(EmploymentHistory)
            .where(EmploymentHistory.user_id == user.id)
            .order_by(EmploymentHistory.start_date.desc())
        )).scalars().all()

        edu_rows = (await self.db.execute(
            select(Education)
            .where(Education.user_id == user.id)
            .order_by(Education.end_date.desc())
        )).scalars().all()

        return {
            "full_name": user.full_name,
            "email": user.email,
            "phone": cp.phone if cp else "",
            "location": cp.location if cp else "",
            "summary": cp.summary if cp else "",
            "total_experience": float(cp.total_experience or 0) if cp else 0,
            "skills": skills,
            "employment": emp_rows,
            "education": edu_rows,
        }

    async def _next_version(self, application_id: str, doc_type: str) -> int:
        count = (await self.db.execute(
            select(func.count(ApplicationDocument.id)).where(
                ApplicationDocument.application_id == application_id,
                ApplicationDocument.document_type == doc_type,
            )
        )).scalar_one()
        return count + 1

    def _write_resume_docx(
        self,
        file_path: str,
        user: User,
        profile_data: dict,
        tailored_summary: str,
        skills: list[str],
    ) -> None:
        try:
            from docx import Document
        except ImportError:
            # Fallback to plain text if python-docx is not installed in a minimal env
            with open(file_path.replace(".docx", ".txt"), "w", encoding="utf-8") as f:
                f.write(f"{user.full_name}\n{user.email}\n\nSUMMARY\n{tailored_summary}\n\nSKILLS\n{', '.join(skills)}\n")
            return

        doc = Document()
        doc.add_heading(user.full_name, level=0)
        contact = " | ".join(p for p in [user.email, profile_data.get("phone"), profile_data.get("location")] if p)
        if contact:
            doc.add_paragraph(contact)

        if tailored_summary:
            doc.add_heading("Professional Summary", level=1)
            doc.add_paragraph(tailored_summary)

        if skills:
            doc.add_heading("Skills", level=1)
            doc.add_paragraph(", ".join(skills))

        if profile_data.get("employment"):
            doc.add_heading("Experience", level=1)
            for emp in profile_data["employment"]:
                dates = f"{emp.start_date or ''} - {'Present' if emp.is_current else (emp.end_date or '')}"
                doc.add_heading(f"{emp.designation} — {emp.company} ({dates})", level=2)
                if emp.description:
                    doc.add_paragraph(emp.description)

        if profile_data.get("education"):
            doc.add_heading("Education", level=1)
            for edu in profile_data["education"]:
                doc.add_paragraph(f"{edu.qualification} in {edu.field_of_study or ''} — {edu.institution}")

        doc.save(file_path)
