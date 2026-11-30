"""
International and Remote Job Portal Adapters.

Implemented public APIs / RSS feeds:
- Remote OK (public JSON API: https://remoteok.com/api)
- Remotive (public JSON API: https://remotive.com/api/remote-jobs)
- We Work Remotely (public RSS feed)

Manual-link-only portals (restricted scraping / auth / anti-bot):
- Y Combinator Jobs, Welcome to the Jungle, Dice, Built In, FlexJobs
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote_plus

import feedparser
import httpx
from bs4 import BeautifulSoup

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities
from app.adapters.greenhouse import _extract_skills_from_text
from app.adapters.restricted_portals import _RestrictedPortalBase


class RemoteOKAdapter(BaseJobSourceAdapter):
    source_name = "remoteok"
    display_name = "Remote OK"
    base_url = "https://remoteok.com"
    category = "international_remote"
    integration_status = "IMPLEMENTED"
    access_method = "public_api"
    automation_supported = False

    API_URL = "https://remoteok.com/api"

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results: list[NormalizedJob] = []
        query = (params.get("query") or "").lower()
        location = (params.get("location") or "").lower()
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
                resp = await client.get(
                    self.API_URL,
                    headers={"User-Agent": "AI-JobPilot/1.0 (https://github.com/ai-jobpilot)"},
                )
                resp.raise_for_status()
                items = resp.json()
                # First element is legal/API notice
                for raw in items[1:]:
                    if not isinstance(raw, dict):
                        continue
                    norm = self._normalize(raw)
                    if not norm:
                        continue
                    if query and query not in f"{norm.job_title} {norm.company_name} {norm.description or ''}".lower():
                        continue
                    if location and location not in (norm.location or "").lower() and location != "remote":
                        continue
                    results.append(norm)
                    if len(results) >= 40:
                        break
        except Exception:
            pass
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        return None

    def _normalize(self, raw: dict) -> Optional[NormalizedJob]:
        title = (raw.get("position") or "").strip()
        company = (raw.get("company") or "").strip()
        if not title or not company:
            return None
        desc_html = raw.get("description") or ""
        desc = BeautifulSoup(desc_html, "html.parser").get_text(separator="\n", strip=True) if desc_html else ""
        tags = [str(t) for t in (raw.get("tags") or []) if t]
        skills = list(dict.fromkeys(tags + _extract_skills_from_text(desc)))[:20]

        posted_at = None
        if raw.get("date"):
            try:
                posted_at = datetime.fromisoformat(str(raw["date"]).replace("Z", "+00:00"))
            except Exception:
                pass

        job_url = raw.get("url") or f"https://remoteok.com/remote-jobs/{raw.get('id')}"
        apply_url = raw.get("apply_url") or job_url

        return NormalizedJob(
            company_name=company,
            job_title=title,
            description=desc[:6000],
            location=raw.get("location") or "Remote",
            work_mode="remote",
            min_salary=raw.get("salary_min") or None,
            max_salary=raw.get("salary_max") or None,
            currency="USD",
            original_url=job_url,
            application_url=apply_url,
            posted_at=posted_at,
            required_skills=skills,
            source_name=self.source_name,
            source_job_id=str(raw.get("id") or job_url),
            raw_data={"id": raw.get("id"), "slug": raw.get("slug")},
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
            can_fetch_details=False,
            supports_pagination=False,
            supports_posting_date=True,
            supports_application_url=True,
            requires_auth=False,
            has_api_or_feed=True,
            automation_supported=False,
            rate_limit_rpm=6,
        )


class RemotiveAdapter(BaseJobSourceAdapter):
    source_name = "remotive"
    display_name = "Remotive"
    base_url = "https://remotive.com"
    category = "international_remote"
    integration_status = "IMPLEMENTED"
    access_method = "public_api"
    automation_supported = False

    API_URL = "https://remotive.com/api/remote-jobs"

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results: list[NormalizedJob] = []
        req_params: dict = {"limit": 40}
        if params.get("query"):
            req_params["search"] = params["query"]
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
                resp = await client.get(self.API_URL, params=req_params)
                resp.raise_for_status()
                for raw in resp.json().get("jobs", []):
                    norm = self._normalize(raw)
                    if norm:
                        results.append(norm)
        except Exception:
            pass
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        return None

    def _normalize(self, raw: dict) -> Optional[NormalizedJob]:
        title = (raw.get("title") or "").strip()
        company = (raw.get("company_name") or "").strip()
        if not title or not company:
            return None
        desc_html = raw.get("description") or ""
        desc = BeautifulSoup(desc_html, "html.parser").get_text(separator="\n", strip=True) if desc_html else ""
        tags = [str(t) for t in (raw.get("tags") or []) if t]
        skills = list(dict.fromkeys(tags + _extract_skills_from_text(desc)))[:20]

        posted_at = None
        if raw.get("publication_date"):
            try:
                posted_at = datetime.fromisoformat(str(raw["publication_date"]).replace("Z", "+00:00"))
            except Exception:
                pass

        return NormalizedJob(
            company_name=company,
            job_title=title,
            description=desc[:6000],
            location=raw.get("candidate_required_location") or "Remote",
            work_mode="remote",
            original_url=raw.get("url"),
            application_url=raw.get("url"),
            posted_at=posted_at,
            required_skills=skills,
            employment_type=raw.get("job_type"),
            source_name=self.source_name,
            source_job_id=str(raw.get("id") or raw.get("url")),
            raw_data={"id": raw.get("id"), "category": raw.get("category")},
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
            can_fetch_details=False,
            supports_pagination=False,
            supports_posting_date=True,
            supports_application_url=True,
            requires_auth=False,
            has_api_or_feed=True,
            automation_supported=False,
            rate_limit_rpm=10,
        )


class WeWorkRemotelyAdapter(BaseJobSourceAdapter):
    source_name = "weworkremotely"
    display_name = "We Work Remotely"
    base_url = "https://weworkremotely.com"
    category = "international_remote"
    integration_status = "IMPLEMENTED"
    access_method = "rss_feed"
    automation_supported = False

    DEFAULT_FEEDS = [
        "https://weworkremotely.com/categories/remote-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-data-science-jobs.rss",
    ]

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results: list[NormalizedJob] = []
        query = (params.get("query") or "").lower()
        feeds = (self.config or {}).get("feed_urls") or self.DEFAULT_FEEDS
        for url in feeds:
            content = await self._safe_get(url)
            if not content:
                continue
            feed = feedparser.parse(content)
            for entry in feed.entries[:30]:
                raw_title = (entry.get("title") or "").strip()
                if not raw_title:
                    continue
                if ":" in raw_title:
                    company, title = [p.strip() for p in raw_title.split(":", 1)]
                else:
                    company, title = "We Work Remotely", raw_title
                desc = BeautifulSoup(entry.get("summary") or "", "html.parser").get_text(separator="\n", strip=True)
                if query and query not in f"{title} {company} {desc}".lower():
                    continue
                posted_at = None
                if entry.get("published_parsed"):
                    try:
                        posted_at = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                    except Exception:
                        pass
                link = entry.get("link") or ""
                results.append(
                    NormalizedJob(
                        company_name=company,
                        job_title=title,
                        description=desc[:6000],
                        location=entry.get("region") or "Remote",
                        work_mode="remote",
                        original_url=link,
                        application_url=link,
                        posted_at=posted_at,
                        required_skills=_extract_skills_from_text(desc),
                        source_name=self.source_name,
                        source_job_id=entry.get("id") or link,
                    )
                )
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
            supports_posting_date=True,
            supports_application_url=True,
            requires_auth=False,
            has_api_or_feed=True,
            automation_supported=False,
            rate_limit_rpm=10,
        )


# ---------------------------------------------------------------------------
# Manual-Link-Only International Portals
# ---------------------------------------------------------------------------
class YCombinatorJobsAdapter(_RestrictedPortalBase):
    source_name = "ycombinator"
    display_name = "Y Combinator Jobs"
    base_url = "https://www.ycombinator.com/jobs"
    category = "international_remote"
    search_url_template = "https://www.ycombinator.com/jobs?query={query}"


class WelcomeToTheJungleAdapter(_RestrictedPortalBase):
    source_name = "welcometothejungle"
    display_name = "Welcome to the Jungle"
    base_url = "https://www.welcometothejungle.com"
    category = "international_remote"
    search_url_template = "https://www.welcometothejungle.com/en/jobs?query={query}&aroundQuery={location}"


class DiceAdapter(_RestrictedPortalBase):
    source_name = "dice"
    display_name = "Dice"
    base_url = "https://www.dice.com"
    category = "international_remote"
    search_url_template = "https://www.dice.com/jobs?q={query}&location={location}"


class BuiltInAdapter(_RestrictedPortalBase):
    source_name = "builtin"
    display_name = "Built In"
    base_url = "https://builtin.com/jobs"
    category = "international_remote"
    search_url_template = "https://builtin.com/jobs?search={query}&location={location}"


class FlexJobsAdapter(_RestrictedPortalBase):
    source_name = "flexjobs"
    display_name = "FlexJobs"
    base_url = "https://www.flexjobs.com"
    category = "international_remote"
    search_url_template = "https://www.flexjobs.com/search?search={query}&location={location}"
