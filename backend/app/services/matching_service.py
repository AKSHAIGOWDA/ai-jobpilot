"""
Explainable AI Job Matching Engine.

Evaluates a job against a candidate's master profile using configurable weights:
- Technical skills: 35%
- Relevant experience: 25%
- Responsibilities: 15%
- Qualifications: 10%
- Location and work mode: 10%
- Salary preference: 5%
"""
from __future__ import annotations

from typing import Optional

from app.models import CandidateProfile, Job

DEFAULT_WEIGHTS = {
    "technical_skills": 35,
    "experience": 25,
    "responsibilities": 15,
    "qualifications": 10,
    "location": 10,
    "salary": 5,
}


class MatchingService:
    """Computes explainable multi-dimension job match scores."""

    async def score_job(
        self,
        job: Job,
        profile: Optional[CandidateProfile],
        candidate_skills: list[str],
        weights: dict = None,
        master_resume_id: Optional[str] = None,
    ) -> dict:
        w = {**DEFAULT_WEIGHTS, **(weights or {})}

        # 1. Technical Skills (35%)
        req_skills = {s.lower().strip() for s in (job.required_skills or []) if s}
        cand_skills_lower = {s.lower().strip() for s in candidate_skills if s}
        matching_skills = sorted(req_skills & cand_skills_lower)
        missing_skills = sorted(req_skills - cand_skills_lower)

        if req_skills:
            skill_score = (len(matching_skills) / len(req_skills)) * 100.0
        else:
            skill_score = 70.0  # Neutral when job doesn't list explicit skills

        # 2. Relevant Experience (25%)
        cand_exp = float(profile.total_experience) if (profile and profile.total_experience is not None) else 0.0
        min_exp = float(job.min_experience) if job.min_experience is not None else 0.0
        max_exp = float(job.max_experience) if job.max_experience is not None else 50.0
        if min_exp <= cand_exp <= max_exp:
            exp_score = 100.0
        elif cand_exp > max_exp:
            exp_score = 80.0
        else:
            gap = min_exp - cand_exp
            exp_score = max(0.0, 100.0 - gap * 20.0)

        # 3. Responsibilities & 4. Qualifications (keyword overlap with summary/designation)
        desc_lower = (job.description or "").lower()
        summary_lower = (profile.summary or "").lower() if profile else ""
        designation_lower = (profile.current_designation or "").lower() if profile else ""

        resp_score = 70.0
        if designation_lower and designation_lower in (job.job_title or "").lower():
            resp_score = 95.0
        elif summary_lower:
            summary_words = {word for word in summary_lower.split() if len(word) > 4}
            if summary_words and desc_lower:
                overlap = sum(1 for word in summary_words if word in desc_lower)
                resp_score = min(100.0, 50.0 + (overlap / max(len(summary_words), 1)) * 100.0)

        qual_score = 75.0  # Baseline when education/certifications are not strictly parsed

        # 5. Location & Work Mode (10%)
        pref_locs = [l.lower() for l in (profile.preferred_locations or [])] if profile else []
        pref_modes = [m.lower() for m in (profile.preferred_work_mode or [])] if profile else []
        job_loc = (job.location or "").lower()
        job_mode = (job.work_mode or "").lower()

        loc_score = 60.0
        if job_mode == "remote" and ("remote" in pref_modes or not pref_modes):
            loc_score = 100.0
        elif pref_locs and any(loc in job_loc for loc in pref_locs):
            loc_score = 100.0
        elif not pref_locs:
            loc_score = 80.0

        # 6. Salary Preference (5%)
        sal_score = 80.0
        if profile and profile.expected_salary and job.max_salary:
            if float(job.max_salary) >= float(profile.expected_salary):
                sal_score = 100.0
            else:
                ratio = float(job.max_salary) / float(profile.expected_salary)
                sal_score = max(0.0, ratio * 100.0)

        # Weighted Sum
        total_weight = sum(w.values()) or 100
        overall = (
            skill_score * w["technical_skills"]
            + exp_score * w["experience"]
            + resp_score * w["responsibilities"]
            + qual_score * w["qualifications"]
            + loc_score * w["location"]
            + sal_score * w["salary"]
        ) / total_weight

        overall = round(overall, 2)
        if overall >= 85:
            recommendation = "STRONG_MATCH"
        elif overall >= 70:
            recommendation = "GOOD_MATCH"
        elif overall >= 50:
            recommendation = "PARTIAL_MATCH"
        else:
            recommendation = "POOR_MATCH"

        concerns = []
        if missing_skills:
            concerns.append(f"Missing skills: {', '.join(missing_skills[:5])}")
        if cand_exp < min_exp:
            concerns.append(f"Experience ({cand_exp} yrs) is below minimum ({min_exp} yrs)")

        reasons = []
        if matching_skills:
            reasons.append(f"Matches {len(matching_skills)} required skills")
        if exp_score >= 90:
            reasons.append("Experience aligns with role requirements")
        if loc_score == 100:
            reasons.append("Location/work mode matches preference")

        return {
            "score": overall,
            "matching_skills": matching_skills,
            "missing_skills": missing_skills,
            "recommendation": recommendation,
            "explanation": {
                "dimension_scores": {
                    "technical_skills": round(skill_score, 2),
                    "experience": round(exp_score, 2),
                    "responsibilities": round(resp_score, 2),
                    "qualifications": round(qual_score, 2),
                    "location": round(loc_score, 2),
                    "salary": round(sal_score, 2),
                },
                "weights": w,
                "reasons_for_recommendation": reasons,
                "potential_concerns": concerns,
                "suggested_resume_id": master_resume_id,
            },
        }
