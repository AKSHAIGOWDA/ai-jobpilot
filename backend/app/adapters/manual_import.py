"""
RSS/Atom feed adapter.
Reads authorized job feeds (many job boards publish RSS/Atom).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import feedparser
import httpx

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities
from app.adapters.greenhouse import _extract_skills_from_text, _infer_work_mode


class RSSFeedAdapter(BaseJobSourceAdapter):
    """
    Reads publicly available RSS/Atom job feeds.
    Many job portals and company career pages publish authorized feeds.
    """

    source_name = "rss_feed"
    automation_supported = False

    def __init__(self, config: dict = None) -> None:
        super().__init__(config)
        self.feed_urls: list[str] = (config or {}).get("feed_urls", [])

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        results = []
        for url in self.feed_urls:
            try:
                content = await self._safe_get(url)
                if not content:
                    continue
                feed = feedparser.parse(content)
                for entry in feed.entries:
                    norm = self._normalize_entry(entry, url)
                    if norm and self._matches_params(norm, params):
                        results.append(norm)
            except Exception:
                continue
        return results

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        content = await self._safe_get(url)
        if not content:
            return None
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(content, "html.parser")
        return NormalizedJob(
            company_name="Unknown",
            job_title=soup.title.string if soup.title else "Unknown",
            description=soup.get_text(separator="\n", strip=True)[:5000],
            original_url=url,
            source_name=self.source_name,
        )

    def _normalize_entry(self, entry, feed_url: str) -> Optional[NormalizedJob]:
        try:
            title = entry.get("title", "").strip()
            if not title:
                return None
            description = entry.get("summary") or entry.get("description") or ""
            link = entry.get("link") or ""

            published_parsed = entry.get("published_parsed")
            posted_at = None
            if published_parsed:
                try:
                    posted_at = datetime(*published_parsed[:6], tzinfo=timezone.utc)
                except Exception:
                    pass

            # Try to extract company from feed
            company = entry.get("author") or entry.get("dc_creator") or "Unknown"
            skills = _extract_skills_from_text(description)
            work_mode = _infer_work_mode(title + " " + description)

            return NormalizedJob(
                company_name=company,
                job_title=title,
                description=description[:5000],
                work_mode=work_mode,
                original_url=link,
                application_url=link,
                posted_at=posted_at,
                required_skills=skills,
                source_name=self.source_name,
                source_job_id=entry.get("id") or link,
                raw_data={"title": title, "link": link},
            )
        except Exception:
            return None

    def _matches_params(self, job: NormalizedJob, params: dict) -> bool:
        query = params.get("query", "").lower()
        if query and query not in f"{job.job_title} {job.description or ''}".lower():
            return False
        return True

    def validate_job_url(self, url: str) -> bool:
        return url.startswith("https://")


class ManualImportAdapter(BaseJobSourceAdapter):
    """
    Manual job URL import adapter.
    Fetches the page and does best-effort extraction.
    Does NOT bypass any authentication or bot checks.
    """

    source_name = "manual_import"
    automation_supported = False

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        return []  # Manual import doesn't bulk search

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        content = await self._safe_get(url)
        if not content:
            return None

        try:
            import json
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, "html.parser")

            # 1. Prefer structured schema.org JobPosting JSON-LD if present
            for script in soup.find_all("script", type="application/ld+json"):
                try:
                    data = json.loads(script.string or "{}")
                    candidates = data if isinstance(data, list) else [data]
                    for item in candidates:
                        if isinstance(item, dict) and item.get("@type") == "JobPosting":
                            title = (item.get("title") or "").strip()
                            org = item.get("hiringOrganization") or {}
                            company = org.get("name") if isinstance(org, dict) else None
                            desc_html = item.get("description") or ""
                            desc = BeautifulSoup(desc_html, "html.parser").get_text(separator="\n", strip=True) if desc_html else ""
                            loc_obj = item.get("jobLocation")
                            location = None
                            if isinstance(loc_obj, dict):
                                addr = loc_obj.get("address") or {}
                                if isinstance(addr, dict):
                                    location = ", ".join(p for p in [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")] if p)
                            posted_at = None
                            if item.get("datePosted"):
                                try:
                                    posted_at = datetime.fromisoformat(str(item["datePosted"]).replace("Z", "+00:00"))
                                except Exception:
                                    pass
                            return NormalizedJob(
                                company_name=company or "Unknown",
                                job_title=title or "Unknown Position",
                                description=desc[:8000] or soup.get_text(separator="\n", strip=True)[:8000],
                                location=location,
                                work_mode=_infer_work_mode(f"{title} {desc} {location or ''}"),
                                posted_at=posted_at,
                                original_url=url,
                                application_url=url,
                                required_skills=_extract_skills_from_text(desc),
                                source_name=self.source_name,
                                source_job_id=url,
                                raw_data={"url": url, "schema": "JobPosting"},
                            )
                except Exception:
                    continue

            # 2. Fallback to HTML headings & meta tags
            title = None
            for selector in ["h1.job-title", "h1[class*='title']", "h1[class*='job']", "h1"]:
                el = soup.select_one(selector)
                if el:
                    title = el.get_text(strip=True)
                    break
            if not title and soup.title:
                title = soup.title.string.strip()

            # Company name from meta or title
            company = None
            meta_site = soup.find("meta", {"property": "og:site_name"})
            if meta_site:
                company = meta_site.get("content", "")

            description = soup.get_text(separator="\n", strip=True)[:8000]
            skills = _extract_skills_from_text(description)
            work_mode = _infer_work_mode(description)

            return NormalizedJob(
                company_name=company or "Unknown",
                job_title=title or "Unknown Position",
                description=description,
                original_url=url,
                application_url=url,
                required_skills=skills,
                work_mode=work_mode,
                source_name=self.source_name,
                source_job_id=url,
                raw_data={"url": url},
            )
        except Exception:
            return None

    def validate_job_url(self, url: str) -> bool:
        return url.startswith("https://")
