"""
Source Adapter Registry.
Centralizes registration, lookup, and capability inspection for all 28+ job source adapters.
"""
from __future__ import annotations

from typing import Optional, Type

from app.adapters.ashby import AshbyAdapter
from app.adapters.ats_extended import (
    CareerPageAdapter,
    ICIMSAdapter,
    OracleRecruitingAdapter,
    SmartRecruitersAdapter,
    WorkdayAdapter,
)
from app.adapters.base import BaseJobSourceAdapter
from app.adapters.greenhouse import GreenhouseAdapter
from app.adapters.international_portals import (
    BuiltInAdapter,
    DiceAdapter,
    FlexJobsAdapter,
    RemoteOKAdapter,
    RemotiveAdapter,
    WeWorkRemotelyAdapter,
    WelcomeToTheJungleAdapter,
    YCombinatorJobsAdapter,
)
from app.adapters.lever import LeverAdapter
from app.adapters.manual_import import ManualImportAdapter, RSSFeedAdapter
from app.adapters.restricted_portals import (
    CutshortAdapter,
    FounditAdapter,
    GlassdoorAdapter,
    HiristAdapter,
    IIMJobsAdapter,
    IndeedAdapter,
    InstahyreAdapter,
    LinkedInAdapter,
    NaukriAdapter,
    ShineAdapter,
    TimesJobsAdapter,
    WellfoundAdapter,
)


class AdapterRegistry:
    """Registry mapping source_name -> adapter class."""

    _registry: dict[str, Type[BaseJobSourceAdapter]] = {
        # ATS & Career Pages
        "greenhouse": GreenhouseAdapter,
        "lever": LeverAdapter,
        "ashby": AshbyAdapter,
        "smartrecruiters": SmartRecruitersAdapter,
        "career_page": CareerPageAdapter,
        "workday": WorkdayAdapter,
        "icims": ICIMSAdapter,
        "oracle_recruiting": OracleRecruitingAdapter,
        # Feeds & Manual
        "rss_feed": RSSFeedAdapter,
        "manual_import": ManualImportAdapter,
        # International & Remote
        "remoteok": RemoteOKAdapter,
        "remotive": RemotiveAdapter,
        "weworkremotely": WeWorkRemotelyAdapter,
        "ycombinator": YCombinatorJobsAdapter,
        "welcometothejungle": WelcomeToTheJungleAdapter,
        "dice": DiceAdapter,
        "builtin": BuiltInAdapter,
        "flexjobs": FlexJobsAdapter,
        # Indian Portals
        "naukri": NaukriAdapter,
        "linkedin": LinkedInAdapter,
        "indeed": IndeedAdapter,
        "foundit": FounditAdapter,
        "instahyre": InstahyreAdapter,
        "cutshort": CutshortAdapter,
        "hirist": HiristAdapter,
        "wellfound": WellfoundAdapter,
        "iimjobs": IIMJobsAdapter,
        "glassdoor": GlassdoorAdapter,
        "shine": ShineAdapter,
        "timesjobs": TimesJobsAdapter,
    }

    @classmethod
    def register(cls, name: str, adapter_cls: Type[BaseJobSourceAdapter]) -> None:
        cls._registry[name.lower()] = adapter_cls

    @classmethod
    def get(cls, name: str, config: dict = None) -> Optional[BaseJobSourceAdapter]:
        adapter_cls = cls._registry.get(name.lower())
        if not adapter_cls:
            return None
        return adapter_cls(config or {})

    @classmethod
    def list_names(cls) -> list[str]:
        return list(cls._registry.keys())

    @classmethod
    def get_all_capabilities(cls, query: str = "", location: str = "") -> list[dict]:
        caps = []
        for name, adapter_cls in cls._registry.items():
            instance = adapter_cls()
            cap = instance.check_source_capabilities()
            meta = instance.get_source_metadata()
            caps.append({
                "source_name": name,
                "display_name": cap.display_name or name,
                "base_url": cap.base_url,
                "category": cap.category,
                "integration_status": cap.integration_status,
                "access_method": cap.access_method,
                "can_search": cap.can_search,
                "can_extract_listings": cap.can_extract_listings,
                "can_fetch_details": cap.can_fetch_details,
                "supports_pagination": cap.supports_pagination,
                "supports_posting_date": cap.supports_posting_date,
                "supports_application_url": cap.supports_application_url,
                "automation_supported": cap.automation_supported,
                "requires_auth": cap.requires_auth,
                "has_api_or_feed": cap.has_api_or_feed,
                "rate_limit_rpm": cap.rate_limit_rpm,
                "manual_only": meta.get("manual_only", False),
                "restriction_note": cap.restriction_note or meta.get("restriction_note"),
                "search_url": instance.build_search_url(query, location),
            })
        return caps
