"""
Greenhouse ATS adapter.
Greenhouse provides a public JSON API for job boards without authentication.
API docs: https://developers.greenhouse.io/job-board.html
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities


class GreenhouseAdapter(BaseJobSourceAdapter):
    """
    Fetches job listings from Greenhouse-hosted job boards.
    Uses the documented public Board API (no auth required, rate-limit friendly).
    
    IMPORTANT: Greenhouse's public API is documented and authorized for programmatic access.
    We use the JSON API endpoint, not HTML scraping.
    """

    source_name = "greenhouse"
    automation_supported = False  # Application submission is not automated

    BOARD_API = "https://boards-api.greenhouse.io/v1/boards/{company}/jobs"
    JOB_API = "https://boards-api.greenhouse.io/v1/boards/{company}/jobs/{job_id}"

    def __init__(self, config: dict = None) -> None:
        super().__init__(config)
        # List of Greenhouse company board slugs to monitor
        self.company_slugs: list[str] = (config or {}).get("company_slugs", [])

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results = []
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            for slug in self.company_slugs:
                try:
                    url = self.BOARD_API.format(company=slug)
                    resp = await client.get(url, params={"content": "true"})
                    resp.raise_for_status()
                    data = resp.json()
                    for job in data.get("jobs", []):
                        norm = self._normalize_greenhouse_job(job, slug)
                        if norm and self._matches_params(norm, params):
                            results.append(norm)
                            if len(results) >= 50:
                                return results
                except Exception:
                    continue
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        # Extract company slug and job ID from URL
        match = re.search(r"greenhouse\.io/([^/]+)/jobs/(\d+)", url)
        if not match:
            return None
        slug, job_id = match.group(1), match.group(2)
        async with httpx.AsyncClient(timeout=20) as client:
            try:
                resp = await client.get(self.JOB_API.format(company=slug, job_id=job_id))
                resp.raise_for_status()
                return self._normalize_greenhouse_job(resp.json(), slug)
            except Exception:
                return None

    def _normalize_greenhouse_job(self, raw: dict, company_slug: str) -> Optional[NormalizedJob]:
        try:
            title = raw.get("title", "").strip()
            if not title:
                return None

            # Parse location
            location = None
            departments = raw.get("departments", [])
            offices = raw.get("offices", [])
            if offices:
                location = ", ".join(o.get("name", "") for o in offices if o.get("name"))

            # Parse description HTML to text
            content = raw.get("content", "") or ""
            if content:
                soup = BeautifulSoup(content, "html.parser")
                description = soup.get_text(separator="\n", strip=True)
            else:
                description = None

            # Extract skills from description (basic extraction)
            required_skills = _extract_skills_from_text(description or "")

            # Determine work mode
            work_mode = _infer_work_mode(title + " " + (location or "") + " " + (description or ""))

            # Build application URL
            job_url = raw.get("absolute_url") or f"https://boards.greenhouse.io/{company_slug}/jobs/{raw.get('id')}"

            posted_at = None
            if raw.get("updated_at"):
                try:
                    posted_at = datetime.fromisoformat(raw["updated_at"].replace("Z", "+00:00"))
                except Exception:
                    pass

            return NormalizedJob(
                company_name=company_slug.replace("-", " ").title(),
                job_title=title,
                description=description,
                location=location,
                work_mode=work_mode,
                original_url=job_url,
                application_url=job_url,
                posted_at=posted_at,
                required_skills=required_skills,
                source_name=self.source_name,
                source_job_id=str(raw.get("id", "")),
                raw_data={"id": raw.get("id"), "title": title, "location": location},
                currency="INR",
            )
        except Exception:
            return None

    def _matches_params(self, job: NormalizedJob, params: dict) -> bool:
        query = (params.get("query") or "").lower()
        if query:
            searchable = f"{job.job_title} {job.company_name} {job.description or ''}".lower()
            if query not in searchable:
                return False
        location = (params.get("location") or "").lower()
        if location and location not in (job.location or "").lower():
            return False
        work_mode = (params.get("work_mode") or "").lower()
        if work_mode and (job.work_mode or "").lower() != work_mode:
            return False
        return True

    def validate_job_url(self, url: str) -> bool:
        return "greenhouse.io" in url or "boards.greenhouse.io" in url

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            can_search=True,
            can_fetch_details=True,
            automation_supported=False,
            requires_auth=False,
            rate_limit_rpm=10,
        )


def _extract_skills_from_text(text: str) -> list[str]:
    """Basic skill extraction from job description text."""
    common_skills = [
        "Python", "JavaScript", "TypeScript", "Java", "Go", "Rust", "SQL", "PostgreSQL",
        "MySQL", "MongoDB", "Redis", "Kafka", "Spark", "Hadoop", "AWS", "GCP", "Azure",
        "Docker", "Kubernetes", "Terraform", "React", "Next.js", "FastAPI", "Django",
        "Node.js", "Git", "Linux", "Bash", "Airflow", "dbt", "Databricks", "Snowflake",
        "Machine Learning", "Deep Learning", "NLP", "TensorFlow", "PyTorch", "Pandas",
        "NumPy", "scikit-learn", "Data Engineering", "ETL", "REST API", "GraphQL",
    ]
    found = []
    text_lower = text.lower()
    for skill in common_skills:
        if skill.lower() in text_lower:
            found.append(skill)
    return found[:20]  # Cap at 20


def _infer_work_mode(text: str) -> Optional[str]:
    text_lower = text.lower()
    if "remote" in text_lower and "hybrid" not in text_lower:
        return "remote"
    if "hybrid" in text_lower:
        return "hybrid"
    if "onsite" in text_lower or "on-site" in text_lower or "in-office" in text_lower:
        return "onsite"
    return None
