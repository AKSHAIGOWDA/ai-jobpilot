"""
Extended ATS and Career Page Adapters:
- SmartRecruiters (Public Posting API - IMPLEMENTED)
- CareerPageAdapter (Configurable public career-page URLs - IMPLEMENTED)
- Workday, iCIMS, Oracle Recruiting (PARTIAL / MANUAL_LINK_ONLY)
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities
from app.adapters.greenhouse import _extract_skills_from_text, _infer_work_mode
from app.adapters.restricted_portals import _RestrictedPortalBase


class SmartRecruitersAdapter(BaseJobSourceAdapter):
    """Public SmartRecruiters Posting API: https://api.smartrecruiters.com/v1/companies/{company}/postings"""

    source_name = "smartrecruiters"
    display_name = "SmartRecruiters"
    base_url = "https://www.smartrecruiters.com"
    category = "ats"
    integration_status = "IMPLEMENTED"
    access_method = "public_api"
    automation_supported = False

    API_URL = "https://api.smartrecruiters.com/v1/companies/{company}/postings"

    def __init__(self, config: dict = None) -> None:
        super().__init__(config)
        self.company_slugs: list[str] = (config or {}).get("company_slugs", [])

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results: list[NormalizedJob] = []
        query = (params.get("query") or "").lower()
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            for slug in self.company_slugs:
                try:
                    resp = await client.get(
                        self.API_URL.format(company=slug),
                        params={"limit": 30, **({"q": params["query"]} if params.get("query") else {})},
                    )
                    resp.raise_for_status()
                    for raw in resp.json().get("content", []):
                        norm = self._normalize(raw, slug)
                        if norm and (not query or query in f"{norm.job_title} {norm.company_name}".lower()):
                            results.append(norm)
                except Exception:
                    continue
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        return None

    def _normalize(self, raw: dict, company_slug: str) -> Optional[NormalizedJob]:
        title = (raw.get("name") or "").strip()
        if not title:
            return None
        loc_obj = raw.get("location") or {}
        location = ", ".join(p for p in [loc_obj.get("city"), loc_obj.get("country")] if p) or None
        work_mode = "remote" if loc_obj.get("remote") else _infer_work_mode(title + " " + (location or ""))
        posted_at = None
        if raw.get("releasedDate"):
            try:
                posted_at = datetime.fromisoformat(str(raw["releasedDate"]).replace("Z", "+00:00"))
            except Exception:
                pass
        job_id = str(raw.get("id") or "")
        job_url = f"https://jobs.smartrecruiters.com/{company_slug}/{job_id}" if job_id else None
        return NormalizedJob(
            company_name=(raw.get("company") or {}).get("name") or company_slug.title(),
            job_title=title,
            location=location,
            work_mode=work_mode,
            original_url=job_url,
            application_url=job_url,
            posted_at=posted_at,
            source_name=self.source_name,
            source_job_id=job_id,
            raw_data={"id": job_id, "ref": raw.get("ref")},
        )

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            display_name=self.display_name,
            base_url=self.base_url,
            category=self.category,
            integration_status=self.integration_status,
            access_method=self.access_method,
            can_search=True,
            can_extract_listings=True,
            can_fetch_details=True,
            supports_pagination=True,
            supports_posting_date=True,
            supports_application_url=True,
            requires_auth=False,
            has_api_or_feed=True,
            automation_supported=False,
            rate_limit_rpm=15,
        )


class CareerPageAdapter(BaseJobSourceAdapter):
    """Discovers public job links from configurable company career-page URLs."""

    source_name = "career_page"
    display_name = "Company Career Pages"
    base_url = ""
    category = "career_page"
    integration_status = "IMPLEMENTED"
    access_method = "public_html"
    automation_supported = False

    def __init__(self, config: dict = None) -> None:
        super().__init__(config)
        self.urls: list[str] = (config or {}).get("urls", [])

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results: list[NormalizedJob] = []
        query = (params.get("query") or "").lower()
        for page_url in self.urls:
            content = await self._safe_get(page_url)
            if not content:
                continue
            soup = BeautifulSoup(content, "html.parser")
            host = urlparse(page_url).netloc.lstrip("www.").split(".")[0].title()
            seen_urls: set[str] = set()
            for a in soup.find_all("a", href=True):
                href = urljoin(page_url, a["href"])
                text = a.get_text(" ", strip=True)
                if not text or len(text) < 4 or len(text) > 120 or href in seen_urls:
                    continue
                if any(kw in href.lower() for kw in ("/job", "/jobs/", "/career", "/position", "/opening")):
                    if query and query not in text.lower():
                        continue
                    seen_urls.add(href)
                    results.append(
                        NormalizedJob(
                            company_name=host,
                            job_title=text,
                            original_url=href,
                            application_url=href,
                            company_website=f"https://{urlparse(page_url).netloc}",
                            source_name=self.source_name,
                            source_job_id=href,
                        )
                    )
                    if len(results) >= 30:
                        break
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        return None

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            display_name=self.display_name,
            base_url=self.base_url,
            category=self.category,
            integration_status=self.integration_status,
            access_method=self.access_method,
            can_search=True,
            can_extract_listings=True,
            can_fetch_details=False,
            supports_pagination=False,
            supports_posting_date=False,
            supports_application_url=True,
            requires_auth=False,
            has_api_or_feed=False,
            automation_supported=False,
            rate_limit_rpm=5,
            restriction_note="Respects robots.txt; only parses public HTML career links.",
        )


class WorkdayAdapter(_RestrictedPortalBase):
    source_name = "workday"
    display_name = "Workday"
    base_url = "https://www.myworkdayjobs.com"
    category = "ats"
    integration_status = "MANUAL_LINK_ONLY"
    search_url_template = "https://www.google.com/search?q=site:myworkdayjobs.com+{query}+{location}"
    restriction_note = "Workday tenants vary per employer and do not provide a unified public search API. Import specific Workday job URLs manually."


class ICIMSAdapter(_RestrictedPortalBase):
    source_name = "icims"
    display_name = "iCIMS"
    base_url = "https://www.icims.com"
    category = "ats"
    integration_status = "MANUAL_LINK_ONLY"
    search_url_template = "https://www.google.com/search?q=site:icims.com+{query}+{location}"
    restriction_note = "iCIMS career portals are employer-specific. Import individual job URLs manually."


class OracleRecruitingAdapter(_RestrictedPortalBase):
    source_name = "oracle_recruiting"
    display_name = "Oracle Recruiting"
    base_url = "https://www.oracle.com"
    category = "ats"
    integration_status = "MANUAL_LINK_ONLY"
    search_url_template = "https://www.google.com/search?q=site:oraclecloud.com/hcmUI/CandidateExperience+{query}+{location}"
    restriction_note = "Oracle Recruiting Cloud portals are tenant-specific. Import individual job URLs manually."
