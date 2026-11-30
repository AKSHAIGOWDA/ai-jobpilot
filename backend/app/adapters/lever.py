"""
Lever ATS adapter.
Lever provides a public REST API for job postings.
API docs: https://hire.lever.co/developer/postings
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities
from app.adapters.greenhouse import _extract_skills_from_text, _infer_work_mode


class LeverAdapter(BaseJobSourceAdapter):
    """
    Fetches job listings from Lever-hosted job boards.
    Uses the documented public Posting API (no auth, authorized for programmatic access).
    """

    source_name = "lever"
    automation_supported = False

    POSTINGS_API = "https://api.lever.co/v0/postings/{company}"
    POSTING_API = "https://api.lever.co/v0/postings/{company}/{posting_id}"

    def __init__(self, config: dict = None) -> None:
        super().__init__(config)
        self.company_slugs: list[str] = (config or {}).get("company_slugs", [])

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results = []
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            for slug in self.company_slugs:
                try:
                    resp = await client.get(
                        self.POSTINGS_API.format(company=slug),
                        params={"mode": "json"},
                    )
                    resp.raise_for_status()
                    postings = resp.json()
                    for posting in postings:
                        norm = self._normalize(posting, slug)
                        if norm and self._matches_params(norm, params):
                            results.append(norm)
                except Exception:
                    continue
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        match = re.search(r"jobs\.lever\.co/([^/]+)/([a-f0-9-]+)", url)
        if not match:
            return None
        slug, posting_id = match.group(1), match.group(2)
        async with httpx.AsyncClient(timeout=20) as client:
            try:
                resp = await client.get(self.POSTING_API.format(company=slug, posting_id=posting_id))
                resp.raise_for_status()
                return self._normalize(resp.json(), slug)
            except Exception:
                return None

    def _normalize(self, raw: dict, company_slug: str) -> Optional[NormalizedJob]:
        try:
            title = raw.get("text", "").strip()
            if not title:
                return None

            # Location
            location_obj = raw.get("categories", {}).get("location", "")
            commitment = raw.get("categories", {}).get("commitment", "")
            location = location_obj or None

            # Description
            description_parts = []
            for section in raw.get("descriptionPlain", ""):
                pass
            description = raw.get("descriptionPlain") or raw.get("description", "")

            skills = _extract_skills_from_text(description or "")
            work_mode = _infer_work_mode(title + " " + (description or "") + " " + (location or ""))

            # Timestamps
            created_at = raw.get("createdAt")
            posted_at = None
            if created_at:
                try:
                    posted_at = datetime.fromtimestamp(created_at / 1000, tz=timezone.utc)
                except Exception:
                    pass

            posting_url = raw.get("hostedUrl") or f"https://jobs.lever.co/{company_slug}/{raw.get('id')}"

            return NormalizedJob(
                company_name=company_slug.replace("-", " ").title(),
                job_title=title,
                description=description,
                location=location,
                work_mode=work_mode,
                original_url=posting_url,
                application_url=posting_url + "/apply",
                posted_at=posted_at,
                required_skills=skills,
                source_name=self.source_name,
                source_job_id=raw.get("id", ""),
                raw_data={"id": raw.get("id"), "title": title},
                currency="INR",
            )
        except Exception:
            return None

    def _matches_params(self, job: NormalizedJob, params: dict) -> bool:
        query = params.get("query", "").lower()
        if query:
            text = f"{job.job_title} {job.company_name} {job.description or ''}".lower()
            if query not in text:
                return False
        return True

    def validate_job_url(self, url: str) -> bool:
        return "jobs.lever.co" in url

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            automation_supported=False,
            rate_limit_rpm=10,
        )
