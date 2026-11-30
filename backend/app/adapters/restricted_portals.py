"""
Adapters for Indian & Restricted Job Portals.

IMPORTANT: These platforms restrict automated scraping and/or automated submission
in their Terms of Service and deploy bot protections. AI JobPilot NEVER bypasses
CAPTCHAs, authentication gates, or anti-bot protections.

Each adapter exposes its official search URL builder, capability flags, and
integration_status="MANUAL_LINK_ONLY".
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import quote_plus

from app.adapters.base import BaseJobSourceAdapter, NormalizedJob, SourceCapabilities


class _RestrictedPortalBase(BaseJobSourceAdapter):
    """Base for portals that require manual search/import or official partner APIs."""

    category: str = "indian_portal"
    integration_status: str = "MANUAL_LINK_ONLY"
    access_method: str = "manual_link"
    automation_supported: bool = False
    search_url_template: str = ""
    restriction_note: str = (
        "Automated scraping and submission are disabled to respect platform terms and bot protections. "
        "Use the official search link or import a specific job URL manually."
    )

    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        return []

    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        return None

    def build_search_url(self, query: str = "", location: str = "") -> str:
        return self.search_url_template.format(
            query=quote_plus(query or ""),
            location=quote_plus(location or ""),
        )

    def get_source_metadata(self) -> dict:
        return {
            "source_name": self.source_name,
            "display_name": self.display_name or self.source_name,
            "base_url": self.base_url,
            "category": self.category,
            "integration_status": self.integration_status,
            "access_method": self.access_method,
            "automation_supported": False,
            "manual_only": True,
            "restriction_note": self.restriction_note,
        }

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            display_name=self.display_name or self.source_name,
            base_url=self.base_url,
            category=self.category,
            integration_status=self.integration_status,
            access_method=self.access_method,
            can_search=False,
            can_extract_listings=False,
            can_fetch_details=False,
            supports_pagination=False,
            supports_posting_date=False,
            supports_application_url=False,
            requires_auth=True,
            has_api_or_feed=False,
            automation_supported=False,
            respects_robots_txt=True,
            rate_limit_rpm=0,
            restriction_note=self.restriction_note,
        )


# ---------------------------------------------------------------------------
# Indian Job Portals (12)
# ---------------------------------------------------------------------------
class NaukriAdapter(_RestrictedPortalBase):
    source_name = "naukri"
    display_name = "Naukri"
    base_url = "https://www.naukri.com/"
    search_url_template = "https://www.naukri.com/{query}-jobs-in-{location}"


class LinkedInAdapter(_RestrictedPortalBase):
    source_name = "linkedin"
    display_name = "LinkedIn Jobs"
    base_url = "https://www.linkedin.com/jobs/"
    search_url_template = "https://www.linkedin.com/jobs/search/?keywords={query}&location={location}"


class IndeedAdapter(_RestrictedPortalBase):
    source_name = "indeed"
    display_name = "Indeed India"
    base_url = "https://in.indeed.com/"
    search_url_template = "https://in.indeed.com/jobs?q={query}&l={location}"


class FounditAdapter(_RestrictedPortalBase):
    source_name = "foundit"
    display_name = "Foundit"
    base_url = "https://www.foundit.in/"
    search_url_template = "https://www.foundit.in/srp/results?query={query}&locations={location}"


class InstahyreAdapter(_RestrictedPortalBase):
    source_name = "instahyre"
    display_name = "Instahyre"
    base_url = "https://www.instahyre.com/"
    search_url_template = "https://www.instahyre.com/search-jobs/?q={query}&l={location}"


class CutshortAdapter(_RestrictedPortalBase):
    source_name = "cutshort"
    display_name = "Cutshort"
    base_url = "https://cutshort.io/"
    search_url_template = "https://cutshort.io/jobs?q={query}&location={location}"


class HiristAdapter(_RestrictedPortalBase):
    source_name = "hirist"
    display_name = "Hirist"
    base_url = "https://www.hirist.tech/"
    search_url_template = "https://www.hirist.tech/search?q={query}"


class WellfoundAdapter(_RestrictedPortalBase):
    source_name = "wellfound"
    display_name = "Wellfound"
    base_url = "https://wellfound.com/"
    search_url_template = "https://wellfound.com/jobs?q={query}&l={location}"


class IIMJobsAdapter(_RestrictedPortalBase):
    source_name = "iimjobs"
    display_name = "IIMJobs"
    base_url = "https://www.iimjobs.com/"
    search_url_template = "https://www.iimjobs.com/search?q={query}"


class GlassdoorAdapter(_RestrictedPortalBase):
    source_name = "glassdoor"
    display_name = "Glassdoor India"
    base_url = "https://www.glassdoor.co.in/"
    search_url_template = "https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword={query}&locKeyword={location}"


class ShineAdapter(_RestrictedPortalBase):
    source_name = "shine"
    display_name = "Shine"
    base_url = "https://www.shine.com/"
    search_url_template = "https://www.shine.com/job-search/{query}-jobs-in-{location}"


class TimesJobsAdapter(_RestrictedPortalBase):
    source_name = "timesjobs"
    display_name = "TimesJobs"
    base_url = "https://www.timesjobs.com/"
    search_url_template = "https://www.timesjobs.com/candidate/job-search.html?searchType=personalizedSearch&txtKeywords={query}&txtLocation={location}"
