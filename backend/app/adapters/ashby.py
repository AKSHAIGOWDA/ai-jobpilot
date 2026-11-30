"""
Ashby ATS adapter.
Ashby provides a documented public Job Board API without authentication.
API docs: https://developers.ashbyhq.com/docs/public-job-posting-api
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities
from app.adapters.greenhouse import _extract_skills_from_text, _infer_work_mode


class AshbyAdapter(BaseJobSourceAdapter):
    """Fetches job listings from Ashby-hosted job boards using the public Posting API."""

    source_name = "ashby"
    automation_supported = False

    BOARD_API = "https://api.ashbyhq.com/posting-api/job-board/{company}"

    def __init__(self, config: dict = None) -> None:
        super().__init__(config)
        self.company_slugs: list[str] = (config or {}).get("company_slugs", [])

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results = []
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            for slug in self.company_slugs:
                try:
                    url = self.BOARD_API.format(company=slug)
                    resp = await client.get(url, params={"includeCompensation": "true"})
                    resp.raise_for_status()
                    data = resp.json()
                    for raw in data.get("jobs", []):
                        norm = self._normalize(raw, slug)
                        if norm and self._matches_params(norm, params):
                            results.append(norm)
                except Exception:
                    continue
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        match = re.search(r"jobs\.ashbyhq\.com/([^/]+)/([a-f0-9-]+)", url)
        if not match:
            return None
        slug, job_id = match.group(1), match.group(2)
        jobs = await self.search_jobs({})
        for job in jobs:
            if job.source_job_id == job_id:
                return job
        return None

    def _normalize(self, raw: dict, company_slug: str) -> Optional[NormalizedJob]:
        try:
            title = (raw.get("title") or "").strip()
            if not title:
                return None

            location = raw.get("location") or None
            if raw.get("isRemote"):
                work_mode = "remote"
            else:
                work_mode = _infer_work_mode(f"{title} {location or ''} {raw.get('descriptionPlain') or ''}")

            description = raw.get("descriptionPlain")
            if not description and raw.get("descriptionHtml"):
                soup = BeautifulSoup(raw["descriptionHtml"], "html.parser")
                description = soup.get_text(separator="\n", strip=True)

            skills = _extract_skills_from_text(description or "")
            job_url = raw.get("jobUrl") or f"https://jobs.ashbyhq.com/{company_slug}/{raw.get('id')}"
            apply_url = raw.get("applyUrl") or job_url

            posted_at = None
            if raw.get("publishedAt"):
                try:
                    posted_at = datetime.fromisoformat(raw["publishedAt"].replace("Z", "+00:00"))
                except Exception:
                    pass

            return NormalizedJob(
                company_name=company_slug.replace("-", " ").title(),
                job_title=title,
                description=description,
                location=location,
                work_mode=work_mode,
                original_url=job_url,
                application_url=apply_url,
                posted_at=posted_at,
                required_skills=skills,
                employment_type=(raw.get("employmentType") or "").lower() or None,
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
        return True

    def validate_job_url(self, url: str) -> bool:
        return "jobs.ashbyhq.com" in url

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            can_search=True,
            can_fetch_details=True,
            automation_supported=False,
            requires_auth=False,
            rate_limit_rpm=10,
        )
