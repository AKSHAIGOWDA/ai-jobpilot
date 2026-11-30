"""
Base adapter interface for all job sources.
Every source-specific adapter must extend BaseJobSourceAdapter.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class NormalizedJob:
    """Platform-independent, normalized job representation."""
    company_name: str
    job_title: str
    description: Optional[str] = None
    location: Optional[str] = None
    work_mode: Optional[str] = None  # remote | hybrid | onsite
    min_experience: Optional[float] = None
    max_experience: Optional[float] = None
    min_salary: Optional[float] = None
    max_salary: Optional[float] = None
    currency: str = "INR"
    original_url: Optional[str] = None
    application_url: Optional[str] = None
    posted_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    employment_type: Optional[str] = None
    company_website: Optional[str] = None
    source_name: Optional[str] = None
    source_job_id: Optional[str] = None
    recruiter_info: Optional[dict] = None
    raw_data: Optional[dict] = None


@dataclass
class SourceCapabilities:
    source_name: str
    display_name: str = ""
    base_url: str = ""
    category: str = "ats"  # indian_portal | international_remote | ats | career_page | feed | manual
    integration_status: str = "IMPLEMENTED"  # IMPLEMENTED | PARTIAL | WAITING_CREDENTIALS | MANUAL_LINK_ONLY | UNSUPPORTED
    access_method: str = "public_api"  # public_api | rss_feed | public_html | manual_link | partner_api
    can_search: bool = True
    can_extract_listings: bool = True
    can_fetch_details: bool = True
    supports_pagination: bool = False
    supports_posting_date: bool = True
    supports_application_url: bool = True
    requires_auth: bool = False
    has_api_or_feed: bool = True
    automation_supported: bool = False
    respects_robots_txt: bool = True
    rate_limit_rpm: int = 10
    restriction_note: Optional[str] = None


class BaseJobSourceAdapter(ABC):
    """Abstract base class for all job source adapters."""

    source_name: str = "unknown"
    display_name: str = "Unknown"
    base_url: str = ""
    category: str = "ats"
    integration_status: str = "IMPLEMENTED"
    access_method: str = "public_api"
    automation_supported: bool = False

    def __init__(self, config: dict[str, Any] = None) -> None:
        self.config = config or {}

    @abstractmethod
    async def search_jobs(self, params: dict) -> list[NormalizedJob]:
        """Search for jobs matching the given parameters."""
        ...

    @abstractmethod
    async def fetch_job_details(self, url: str) -> Optional[NormalizedJob]:
        """Fetch and normalize the full details of a single job."""
        ...

    def normalize_job(self, raw: dict) -> NormalizedJob:
        raise NotImplementedError

    def validate_job_url(self, url: str) -> bool:
        return url.startswith("https://")

    def build_search_url(self, query: str = "", location: str = "") -> Optional[str]:
        return self.base_url or None

    def get_source_metadata(self) -> dict:
        return {
            "source_name": self.source_name,
            "display_name": self.display_name or self.source_name,
            "base_url": self.base_url,
            "category": self.category,
            "integration_status": self.integration_status,
            "access_method": self.access_method,
            "automation_supported": self.automation_supported,
            "manual_only": self.integration_status == "MANUAL_LINK_ONLY",
        }

    def check_source_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            source_name=self.source_name,
            display_name=self.display_name or self.source_name,
            base_url=self.base_url,
            category=self.category,
            integration_status=self.integration_status,
            access_method=self.access_method,
            automation_supported=self.automation_supported,
        )

    async def _safe_get(self, url: str, headers: dict = None, timeout: int = 15) -> Optional[bytes]:
        import httpx
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
                resp = await client.get(url, headers=headers or {
                    "User-Agent": "AI-JobPilot/1.0 (job research tool; contact: admin@jobpilot.dev)"
                })
                resp.raise_for_status()
                return resp.content
        except Exception:
            return None
