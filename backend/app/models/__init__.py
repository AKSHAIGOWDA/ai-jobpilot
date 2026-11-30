"""
SQLAlchemy ORM Models for AI JobPilot.
All models are defined here and imported by Alembic for migrations.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.database import Base

# Use JSONB for PostgreSQL, JSON for SQLite
_JSON = JSON


# ---------------------------------------------------------------------------
# Users & Auth
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="USER")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    profile: Mapped[Optional["CandidateProfile"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    invitations_sent: Mapped[list["Invitation"]] = relationship(back_populates="inviter", foreign_keys="Invitation.invited_by")
    candidate_skills: Mapped[list["CandidateSkill"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    employment_history: Mapped[list["EmploymentHistory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    education: Mapped[list["Education"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    resumes: Mapped[list["Resume"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    saved_jobs: Mapped[list["SavedJob"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    automation_rules: Mapped[list["AutomationRule"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    job_matches: Mapped[list["JobMatch"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    job_verifications: Mapped[list["JobVerification"]] = relationship(back_populates="user")
    email_connections: Mapped[list["EmailConnection"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    email_events: Mapped[list["EmailEvent"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    background_tasks: Mapped[list["BackgroundTask"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="user")


class Invitation(Base):
    __tablename__ = "invitations"

    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    invited_by: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    inviter: Mapped["User"] = relationship(back_populates="invitations_sent", foreign_keys=[invited_by])


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship()


# ---------------------------------------------------------------------------
# Candidate Profile
# ---------------------------------------------------------------------------
class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, unique=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_experience: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    current_designation: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    current_company: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    current_salary: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    expected_salary: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    notice_period: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    preferred_work_mode: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    preferred_locations: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    portfolio_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    github_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    job_preferences: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    automation_consent: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)

    user: Mapped["User"] = relationship(back_populates="profile")


class Skill(Base):
    __tablename__ = "skills"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    aliases: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)

    candidate_skills: Mapped[list["CandidateSkill"]] = relationship(back_populates="skill")


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_id", name="uq_candidate_skill"),)

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    skill_id: Mapped[str] = mapped_column(String(36), ForeignKey("skills.id"), nullable=False)
    proficiency: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    years_experience: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)

    user: Mapped["User"] = relationship(back_populates="candidate_skills")
    skill: Mapped["Skill"] = relationship(back_populates="candidate_skills")


class EmploymentHistory(Base):
    __tablename__ = "employment_history"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    designation: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    technologies: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)

    user: Mapped["User"] = relationship(back_populates="employment_history")


class Education(Base):
    __tablename__ = "education"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    institution: Mapped[str] = mapped_column(String(255), nullable=False)
    qualification: Mapped[str] = mapped_column(String(255), nullable=False)
    field_of_study: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    grade: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    user: Mapped["User"] = relationship(back_populates="education")


class Resume(Base):
    __tablename__ = "resumes"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    parsed_content: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    is_master: Mapped[bool] = mapped_column(Boolean, default=False)
    parse_status: Mapped[str] = mapped_column(String(20), default="pending")
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="resumes")
    applications: Mapped[list["Application"]] = relationship(back_populates="resume")


# ---------------------------------------------------------------------------
# Job Sources & Jobs
# ---------------------------------------------------------------------------
class JobSource(Base):
    __tablename__ = "job_sources"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="ats")  # indian_portal | international_remote | ats | career_page | feed | manual
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    base_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    automation_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    integration_status: Mapped[str] = mapped_column(String(40), default="IMPLEMENTED")  # IMPLEMENTED | PARTIAL | WAITING_CREDENTIALS | MANUAL_LINK_ONLY | UNSUPPORTED
    access_method: Mapped[str] = mapped_column(String(50), default="public_api")  # public_api | rss_feed | public_html | manual_link | partner_api
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    jobs_discovered_count: Mapped[int] = mapped_column(Integer, default=0)
    configuration: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)

    listings: Mapped[list["JobSourceListing"]] = relationship(back_populates="source")
    capabilities: Mapped[Optional["SourceCapability"]] = relationship(back_populates="source", uselist=False, cascade="all, delete-orphan")
    sync_logs: Mapped[list["SourceSyncLog"]] = relationship(back_populates="source", cascade="all, delete-orphan")


class SourceCapability(Base):
    __tablename__ = "source_capabilities"

    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("job_sources.id"), nullable=False, unique=True)
    can_search: Mapped[bool] = mapped_column(Boolean, default=False)
    can_extract_listings: Mapped[bool] = mapped_column(Boolean, default=False)
    can_extract_details: Mapped[bool] = mapped_column(Boolean, default=False)
    supports_pagination: Mapped[bool] = mapped_column(Boolean, default=False)
    supports_posting_date: Mapped[bool] = mapped_column(Boolean, default=False)
    supports_application_url: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_auth: Mapped[bool] = mapped_column(Boolean, default=False)
    has_api_or_feed: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=10)
    automation_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    restriction_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    source: Mapped["JobSource"] = relationship(back_populates="capabilities")


class JobDiscoveryRun(Base):
    __tablename__ = "job_discovery_runs"

    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    trigger_type: Mapped[str] = mapped_column(String(30), default="manual")  # manual | scheduled | resume_driven
    status: Mapped[str] = mapped_column(String(30), default="running")
    queries_used: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    sources_checked: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    new_jobs_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SourceSyncLog(Base):
    __tablename__ = "source_sync_logs"

    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("job_sources.id"), nullable=False, index=True)
    discovery_run_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("job_discovery_runs.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="success")  # success | error | skipped
    jobs_fetched: Mapped[int] = mapped_column(Integer, default=0)
    new_jobs: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    source: Mapped["JobSource"] = relationship(back_populates="sync_logs")


class Job(Base):
    __tablename__ = "jobs"

    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    work_mode: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    min_experience: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    max_experience: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    min_salary: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    max_salary: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    original_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True, unique=True)
    application_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    normalized_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    required_skills: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    preferred_skills: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    recruiter_info: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    company_website: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    source_listings: Mapped[list["JobSourceListing"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    verifications: Mapped[list["JobVerification"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    matches: Mapped[list["JobMatch"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    saved_by: Mapped[list["SavedJob"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class JobSourceListing(Base):
    __tablename__ = "job_source_listings"
    __table_args__ = (UniqueConstraint("job_id", "source_id", "source_job_id", name="uq_job_source_listing"),)

    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id"), nullable=False)
    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("job_sources.id"), nullable=False)
    source_job_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_data: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)

    job: Mapped["Job"] = relationship(back_populates="source_listings")
    source: Mapped["JobSource"] = relationship(back_populates="listings")


# ---------------------------------------------------------------------------
# Verification & Matching
# ---------------------------------------------------------------------------
class JobVerification(Base):
    __tablename__ = "job_verifications"

    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="NEEDS_REVIEW")
    evidence: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    warning_flags: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    missing_evidence: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verification_method: Mapped[str] = mapped_column(String(50), default="automated")

    job: Mapped["Job"] = relationship(back_populates="verifications")
    user: Mapped["User"] = relationship(back_populates="job_verifications")


class JobMatch(Base):
    __tablename__ = "job_matches"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_job_match"),)

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id"), nullable=False)
    score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False, default=0)
    matching_skills: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    missing_skills: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    explanation: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    recommendation: Mapped[str] = mapped_column(String(30), default="POOR_MATCH")

    user: Mapped["User"] = relationship(back_populates="job_matches")
    job: Mapped["Job"] = relationship(back_populates="matches")


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_saved_job"),)

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id"), nullable=False)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_ignored: Mapped[bool] = mapped_column(Boolean, default=False)
    is_shortlisted: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="saved_jobs")
    job: Mapped["Job"] = relationship(back_populates="saved_by")


# ---------------------------------------------------------------------------
# Automation
# ---------------------------------------------------------------------------
class AutomationRule(Base):
    __tablename__ = "automation_rules"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    min_match_score: Mapped[float] = mapped_column(Numeric(5, 2), default=85.0)
    min_verification_score: Mapped[int] = mapped_column(Integer, default=80)
    daily_application_limit: Mapped[int] = mapped_column(Integer, default=5)
    allowed_titles: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    allowed_locations: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    excluded_companies: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)
    salary_preferences: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    allowed_sources: Mapped[Optional[list]] = mapped_column(_JSON, nullable=True)

    user: Mapped["User"] = relationship(back_populates="automation_rules")


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_application"),)

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id"), nullable=False)
    resume_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("resumes.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="DISCOVERED", index=True)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    application_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    submission_method: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    submission_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    recruiter_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    follow_up_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="applications")
    job: Mapped["Job"] = relationship(back_populates="applications")
    resume: Mapped[Optional["Resume"]] = relationship(back_populates="applications")
    status_history: Mapped[list["ApplicationStatusHistory"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    documents: Mapped[list["ApplicationDocument"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    interviews: Mapped[list["Interview"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    email_events: Mapped[list["EmailEvent"]] = relationship(back_populates="application")


class ApplicationStatusHistory(Base):
    __tablename__ = "application_status_history"

    application_id: Mapped[str] = mapped_column(String(36), ForeignKey("applications.id"), nullable=False)
    previous_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    application: Mapped["Application"] = relationship(back_populates="status_history")


class ApplicationDocument(Base):
    __tablename__ = "application_documents"

    application_id: Mapped[str] = mapped_column(String(36), ForeignKey("applications.id"), nullable=False)
    document_type: Mapped[str] = mapped_column(String(30), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    approved_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    generated_by: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    application: Mapped["Application"] = relationship(back_populates="documents")


class Interview(Base):
    __tablename__ = "interviews"

    application_id: Mapped[str] = mapped_column(String(36), ForeignKey("applications.id"), nullable=False)
    interview_type: Mapped[str] = mapped_column(String(50), nullable=False)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    meeting_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    interviewer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="scheduled")

    application: Mapped["Application"] = relationship(back_populates="interviews")


# ---------------------------------------------------------------------------
# Email Integration
# ---------------------------------------------------------------------------
class EmailConnection(Base):
    __tablename__ = "email_connections"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, unique=True)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    encrypted_credentials: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    connected: Mapped[bool] = mapped_column(Boolean, default=False)
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="email_connections")


class EmailEvent(Base):
    __tablename__ = "email_events"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    application_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("applications.id"), nullable=True)
    provider_message_id: Mapped[str] = mapped_column(String(255), nullable=False)
    classification: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Numeric(5, 4), nullable=True)
    event_metadata: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reviewed_by_user: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped["User"] = relationship(back_populates="email_events")
    application: Mapped[Optional["Application"]] = relationship(back_populates="email_events")


# ---------------------------------------------------------------------------
# Notifications & System
# ---------------------------------------------------------------------------
class Notification(Base):
    __tablename__ = "notifications"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    action_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="notifications")


class BackgroundTask(Base):
    __tablename__ = "background_tasks"

    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    task_type: Mapped[str] = mapped_column(String(100), nullable=False)
    task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="background_tasks")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    metadata: Mapped[Optional[dict]] = mapped_column(_JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")
