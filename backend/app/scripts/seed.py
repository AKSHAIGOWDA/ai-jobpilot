"""
Database seed script: creates all 30+ job sources, capabilities, and super admin.
"""
from __future__ import annotations

import logging

from sqlalchemy import select

logger = logging.getLogger("jobpilot.seed")

DEFAULT_CONFIGS = {
    "greenhouse": {"company_slugs": ["stripe", "databricks"]},
    "lever": {"company_slugs": []},
    "ashby": {"company_slugs": ["linear"]},
    "smartrecruiters": {"company_slugs": []},
    "career_page": {"urls": []},
    "rss_feed": {"feed_urls": []},
}


async def seed_job_sources():
    from app.adapters.registry import AdapterRegistry
    from app.core.database import AsyncSessionLocal
    from app.models import JobSource, SourceCapability

    async with AsyncSessionLocal() as db:
        for cap in AdapterRegistry.get_all_capabilities():
            name = cap["source_name"]
            default_cfg = DEFAULT_CONFIGS.get(name, {})
            # Enable implemented public sources by default; keep manual_link_only enabled=False for discovery
            default_enabled = cap["can_search"] and name not in ("lever", "smartrecruiters", "career_page", "rss_feed")

            result = await db.execute(select(JobSource).where(JobSource.name == name))
            source = result.scalar_one_or_none()
            if not source:
                source = JobSource(
                    name=name,
                    display_name=cap["display_name"],
                    category=cap["category"],
                    source_type=cap["category"],
                    base_url=cap["base_url"] or None,
                    enabled=default_enabled,
                    automation_supported=cap["automation_supported"],
                    integration_status=cap["integration_status"],
                    access_method=cap["access_method"],
                    configuration=default_cfg,
                )
                db.add(source)
                await db.flush()
            else:
                source.display_name = cap["display_name"]
                source.category = cap["category"]
                source.integration_status = cap["integration_status"]
                source.access_method = cap["access_method"]
                if source.configuration is None and default_cfg:
                    source.configuration = default_cfg

            cap_row = (await db.execute(
                select(SourceCapability).where(SourceCapability.source_id == source.id)
            )).scalar_one_or_none()
            if not cap_row:
                db.add(
                    SourceCapability(
                        source_id=source.id,
                        can_search=cap["can_search"],
                        can_extract_listings=cap["can_extract_listings"],
                        can_extract_details=cap["can_fetch_details"],
                        supports_pagination=cap["supports_pagination"],
                        supports_posting_date=cap["supports_posting_date"],
                        supports_application_url=cap["supports_application_url"],
                        requires_auth=cap["requires_auth"],
                        has_api_or_feed=cap["has_api_or_feed"],
                        rate_limit_rpm=cap["rate_limit_rpm"],
                        automation_supported=cap["automation_supported"],
                        restriction_note=cap.get("restriction_note"),
                    )
                )
        await db.commit()


async def bootstrap_super_admin():
    """Create the first super admin user (run once)."""
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.core.security import hash_password
    from app.models import CandidateProfile, User

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == settings.SUPER_ADMIN_EMAIL))
        if result.scalar_one_or_none():
            logger.info("Super admin already exists")
            return

        admin = User(
            email=settings.SUPER_ADMIN_EMAIL,
            full_name="System Administrator",
            password_hash=hash_password(settings.SUPER_ADMIN_PASSWORD),
            role="SUPER_ADMIN",
            is_active=True,
            email_verified=True,
        )
        db.add(admin)
        await db.flush()

        profile = CandidateProfile(user_id=admin.id)
        db.add(profile)
        await db.commit()
        logger.info(f"Super admin created: {settings.SUPER_ADMIN_EMAIL}")


async def main():
    await bootstrap_super_admin()
    await seed_job_sources()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
