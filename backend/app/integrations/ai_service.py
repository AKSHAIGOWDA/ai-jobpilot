"""
AI Service — provider-independent interface.
Falls back to rule-based logic when no LLM is available.
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any, Optional

from app.core.config import settings


class AIServiceInterface(ABC):
    @abstractmethod
    async def analyze_job_description(self, description: str) -> dict:
        """Extract structured info from a JD."""
        ...

    @abstractmethod
    async def match_job_to_profile(self, job: dict, profile: dict, weights: dict) -> dict:
        """Score a job against a candidate profile."""
        ...

    @abstractmethod
    async def generate_cover_letter(self, job: dict, profile: dict, resume_summary: str) -> str:
        """Generate a job-specific cover letter."""
        ...

    @abstractmethod
    async def tailor_resume_summary(self, job: dict, profile: dict) -> str:
        """Return a tailored professional summary for the job."""
        ...

    @abstractmethod
    async def assess_job_authenticity(self, job: dict) -> dict:
        """Return fraud indicators and authenticity signals."""
        ...

    @abstractmethod
    async def answer_application_question(self, question: str, profile: dict, job: dict) -> Optional[str]:
        """Generate an answer to an application question using ONLY profile data."""
        ...

    @abstractmethod
    async def prepare_interview_guide(self, job: dict, profile: dict) -> dict:
        """Generate interview preparation material."""
        ...

    @abstractmethod
    async def chat(self, message: str, context: dict) -> str:
        """Career assistant chat."""
        ...


class RuleBasedAIService(AIServiceInterface):
    """
    Rule-based fallback that works without any LLM.
    Uses keyword matching, templates, and heuristics.
    """

    async def analyze_job_description(self, description: str) -> dict:
        from app.adapters.greenhouse import _extract_skills_from_text, _infer_work_mode
        skills = _extract_skills_from_text(description)
        work_mode = _infer_work_mode(description)
        return {
            "required_skills": skills,
            "preferred_skills": [],
            "work_mode": work_mode,
            "experience_range": _extract_experience(description),
            "analysis_method": "rule_based",
        }

    async def match_job_to_profile(self, job: dict, profile: dict, weights: dict = None) -> dict:
        weights = weights or {
            "technical_skills": 35,
            "experience": 25,
            "responsibilities": 15,
            "qualifications": 10,
            "location": 10,
            "salary": 5,
        }
        required_skills = set(s.lower() for s in (job.get("required_skills") or []))
        candidate_skills = set(s.lower() for s in (profile.get("skills") or []))
        matching = list(required_skills & candidate_skills)
        missing = list(required_skills - candidate_skills)
        skill_score = (len(matching) / max(len(required_skills), 1)) * 100

        # Experience score
        exp_score = 0.0
        exp = profile.get("total_experience", 0) or 0
        min_exp = job.get("min_experience", 0) or 0
        max_exp = job.get("max_experience", 99) or 99
        if min_exp <= exp <= max_exp:
            exp_score = 100.0
        elif exp > max_exp:
            exp_score = 80.0
        elif exp < min_exp:
            gap = min_exp - exp
            exp_score = max(0, 100 - gap * 20)

        # Location score
        pref_locations = [l.lower() for l in (profile.get("preferred_locations") or [])]
        job_location = (job.get("location") or "").lower()
        loc_score = 100.0 if any(l in job_location for l in pref_locations) or not pref_locations else 50.0
        if job.get("work_mode") == "remote":
            loc_score = 100.0

        # Weighted total
        total = (
            skill_score * weights["technical_skills"] / 100 +
            exp_score * weights["experience"] / 100 +
            loc_score * weights["location"] / 100
        )
        # Normalize to 100
        weight_sum = weights["technical_skills"] + weights["experience"] + weights["location"]
        total = total / (weight_sum / 100)

        if total >= 85:
            recommendation = "STRONG_MATCH"
        elif total >= 70:
            recommendation = "GOOD_MATCH"
        elif total >= 50:
            recommendation = "PARTIAL_MATCH"
        else:
            recommendation = "POOR_MATCH"

        return {
            "score": round(total, 2),
            "matching_skills": matching,
            "missing_skills": missing,
            "recommendation": recommendation,
            "explanation": {
                "skill_score": round(skill_score, 2),
                "experience_score": round(exp_score, 2),
                "location_score": round(loc_score, 2),
                "analysis_method": "rule_based",
            },
        }

    async def generate_cover_letter(self, job: dict, profile: dict, resume_summary: str) -> str:
        name = profile.get("full_name", "Applicant")
        title = job.get("job_title", "this position")
        company = job.get("company_name", "your company")
        summary = resume_summary or profile.get("summary", "")
        exp = profile.get("total_experience", 0)
        skills_list = ", ".join((profile.get("skills") or [])[:5])
        return f"""Dear Hiring Team at {company},

I am writing to express my strong interest in the {title} position at {company}.

{summary}

With {exp} years of experience, I bring expertise in {skills_list}. I am confident that my background aligns well with what {company} is looking for.

I would welcome the opportunity to discuss how my experience can contribute to your team.

Best regards,
{name}

---
Note: This cover letter was generated based on your profile information. Please review and personalize before submitting.
"""

    async def tailor_resume_summary(self, job: dict, profile: dict) -> str:
        return profile.get("summary") or "Experienced professional seeking opportunities aligned with my skills and experience."

    async def assess_job_authenticity(self, job: dict) -> dict:
        """Rule-based fraud signal detection."""
        flags = []
        description = (job.get("description") or "").lower()
        url = (job.get("original_url") or "").lower()
        salary_min = job.get("min_salary", 0) or 0
        salary_max = job.get("max_salary", 0) or 0

        # Fraud signals
        fraud_phrases = [
            "pay registration fee", "registration fee", "processing fee",
            "send money", "wire transfer", "work from home earn",
            "no experience required earn", "guaranteed income",
            "send your bank details", "social security number",
        ]
        for phrase in fraud_phrases:
            if phrase in description:
                flags.append({"type": "fraud_phrase", "detail": phrase})

        # Unrealistic salary
        if salary_max > 10_000_000:  # 1 Cr per month in INR — unrealistic
            flags.append({"type": "unrealistic_salary", "detail": f"max_salary={salary_max}"})

        # HTTP (not HTTPS)
        if url and url.startswith("http://"):
            flags.append({"type": "insecure_url", "detail": url})

        # Score
        base_score = 70
        score = max(0, base_score - len(flags) * 15)
        status = "LIKELY_LEGITIMATE" if not flags else ("SUSPICIOUS" if len(flags) >= 2 else "NEEDS_REVIEW")

        return {
            "score": score,
            "status": status,
            "warning_flags": flags,
            "evidence": {"checks_performed": ["keyword_scan", "salary_check", "url_check"]},
            "analysis_method": "rule_based",
        }

    async def answer_application_question(self, question: str, profile: dict, job: dict) -> Optional[str]:
        """Only answer from profile data — never invent facts."""
        q = question.lower()
        if "experience" in q and "year" in q:
            return str(profile.get("total_experience", ""))
        if "current salary" in q or "current ctc" in q:
            return str(profile.get("current_salary", ""))
        if "expected salary" in q or "expected ctc" in q:
            return str(profile.get("expected_salary", ""))
        if "notice period" in q:
            return str(profile.get("notice_period", ""))
        if "location" in q:
            return profile.get("location", "")
        # Cannot answer — return None to pause automation
        return None

    async def prepare_interview_guide(self, job: dict, profile: dict) -> dict:
        title = job.get("job_title", "this role")
        skills = job.get("required_skills") or []
        return {
            "overview": f"Interview preparation for {title}",
            "technical_topics": skills[:10],
            "behavioral_questions": [
                "Tell me about yourself",
                "Describe a challenging project you completed",
                "How do you handle deadlines?",
                "Tell me about a time you resolved a conflict",
                "Where do you see yourself in 5 years?",
            ],
            "tips": [
                "Research the company before the interview",
                "Prepare specific examples using the STAR method",
                "Review your resume and be ready to discuss every point",
            ],
            "analysis_method": "rule_based",
        }

    async def chat(self, message: str, context: dict) -> str:
        msg_lower = message.lower()
        apps = context.get("applications", [])
        matches = context.get("strong_matches", 0)

        if "best match" in msg_lower or "top match" in msg_lower:
            return f"You currently have {matches} strong job matches. Visit 'My Matches' to review them."
        if "applied" in msg_lower or "application" in msg_lower:
            total = len(apps)
            return f"You have {total} applications tracked. Visit 'Applications' for a detailed breakdown."
        if "follow" in msg_lower:
            overdue = [a for a in apps if a.get("follow_up_overdue")]
            return f"You have {len(overdue)} applications that need follow-up."
        return "I'm your AI career assistant. Ask me about your job matches, applications, or interview preparation."


class OllamaAIService(AIServiceInterface):
    """
    Ollama-backed AI service.
    Requires Ollama running locally with the configured model.
    """

    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is None:
            import ollama
            self._client = ollama.AsyncClient(host=settings.OLLAMA_BASE_URL)
        return self._client

    async def _chat(self, system: str, user: str) -> str:
        try:
            client = self._get_client()
            response = await client.chat(
                model=settings.OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return response["message"]["content"]
        except Exception as e:
            raise RuntimeError(f"Ollama error: {e}") from e

    async def analyze_job_description(self, description: str) -> dict:
        system = (
            "You are a job description analyzer. Extract structured information. "
            "Return ONLY valid JSON with keys: required_skills (list), preferred_skills (list), "
            "work_mode (remote|hybrid|onsite|null), experience_range (dict with min and max as numbers or null). "
            "Do not include markdown formatting."
        )
        result = await self._chat(system, f"Analyze this job description:\n\n{description[:3000]}")
        try:
            return json.loads(result)
        except Exception:
            fallback = RuleBasedAIService()
            return await fallback.analyze_job_description(description)

    async def match_job_to_profile(self, job: dict, profile: dict, weights: dict = None) -> dict:
        # Use rule-based for scoring, Ollama for explanation
        fallback = RuleBasedAIService()
        base = await fallback.match_job_to_profile(job, profile, weights)
        try:
            system = (
                "You are a career advisor. Explain in 2-3 sentences why this job is or isn't a good match. "
                "Be specific. Use only the information provided."
            )
            explanation_text = await self._chat(
                system,
                f"Job: {job.get('job_title')} at {job.get('company_name')}\n"
                f"Match score: {base['score']}\n"
                f"Matching skills: {base['matching_skills']}\n"
                f"Missing skills: {base['missing_skills']}"
            )
            base["explanation"]["narrative"] = explanation_text
        except Exception:
            pass
        return base

    async def generate_cover_letter(self, job: dict, profile: dict, resume_summary: str) -> str:
        system = (
            "You are a professional cover letter writer. Write a concise, professional cover letter "
            "using ONLY the information provided about the candidate. "
            "Do NOT invent experience, skills, or achievements. "
            "If information is missing, work around it without fabricating. "
            "Keep it under 350 words."
        )
        prompt = (
            f"Job Title: {job.get('job_title')}\n"
            f"Company: {job.get('company_name')}\n"
            f"Required Skills: {', '.join(job.get('required_skills') or [])}\n\n"
            f"Candidate Name: {profile.get('full_name')}\n"
            f"Experience: {profile.get('total_experience')} years\n"
            f"Summary: {resume_summary}\n"
            f"Skills: {', '.join((profile.get('skills') or [])[:10])}"
        )
        try:
            return await self._chat(system, prompt)
        except Exception:
            fallback = RuleBasedAIService()
            return await fallback.generate_cover_letter(job, profile, resume_summary)

    async def tailor_resume_summary(self, job: dict, profile: dict) -> str:
        system = (
            "Rewrite the candidate's professional summary to highlight relevance to the given job. "
            "Use ONLY facts from the original summary. Do not invent experience or skills. "
            "Keep under 100 words."
        )
        prompt = (
            f"Job: {job.get('job_title')} requiring {', '.join((job.get('required_skills') or [])[:5])}\n"
            f"Original summary: {profile.get('summary', '')}"
        )
        try:
            return await self._chat(system, prompt)
        except Exception:
            fallback = RuleBasedAIService()
            return await fallback.tailor_resume_summary(job, profile)

    async def assess_job_authenticity(self, job: dict) -> dict:
        # Start with rule-based flags, enrich with LLM
        fallback = RuleBasedAIService()
        base = await fallback.assess_job_authenticity(job)
        return base  # LLM enrichment can be added in Phase 3

    async def answer_application_question(self, question: str, profile: dict, job: dict) -> Optional[str]:
        fallback = RuleBasedAIService()
        return await fallback.answer_application_question(question, profile, job)

    async def prepare_interview_guide(self, job: dict, profile: dict) -> dict:
        system = (
            "You are a career coach. Create a concise interview preparation guide. "
            "Return JSON with keys: technical_topics (list), behavioral_questions (list), tips (list). "
            "No markdown."
        )
        prompt = f"Job: {job.get('job_title')} at {job.get('company_name')}\nSkills required: {', '.join((job.get('required_skills') or [])[:10])}"
        try:
            result = await self._chat(system, prompt)
            data = json.loads(result)
            data["analysis_method"] = "ollama"
            return data
        except Exception:
            fallback = RuleBasedAIService()
            return await fallback.prepare_interview_guide(job, profile)

    async def chat(self, message: str, context: dict) -> str:
        system = (
            "You are an AI career assistant for JobPilot. "
            "You help users with their job search using their personal data. "
            "Be concise, specific, and helpful. "
            "NEVER invent data — use only what's provided in the context."
        )
        context_text = json.dumps(context, default=str)[:2000]
        prompt = f"User context:\n{context_text}\n\nUser question: {message}"
        try:
            return await self._chat(system, prompt)
        except Exception:
            fallback = RuleBasedAIService()
            return await fallback.chat(message, context)


def get_ai_service() -> AIServiceInterface:
    """Factory: returns the configured AI service."""
    if settings.AI_PROVIDER == "ollama":
        return OllamaAIService()
    # TODO: OpenAI and Anthropic providers in Phase 3
    return RuleBasedAIService()


def _extract_experience(text: str) -> dict:
    import re
    patterns = [
        r"(\d+)\+?\s*(?:-\s*(\d+))?\s*years?\s+of\s+experience",
        r"(\d+)\s*-\s*(\d+)\s*years?",
        r"minimum\s+(\d+)\s+years?",
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            groups = [g for g in m.groups() if g is not None]
            if len(groups) >= 2:
                return {"min": int(groups[0]), "max": int(groups[1])}
            return {"min": int(groups[0]), "max": None}
    return {"min": None, "max": None}
