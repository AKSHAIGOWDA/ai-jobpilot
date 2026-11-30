"""
Pydantic schemas for Jobs, Verification, Matching, Applications.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------
class JobResponse(BaseModel):
    id: str
    company_name: str
    job_title: str
    description: Optional[str]
    location: Optional[str]
    work_mode: Optional[str]
    min_experience: Optional[float]
    max_experience: Optional[float]
    min_salary: Optional[float]
    max_salary: Optional[float]
    currency: str
    original_url: Optional[str]
    application_url: Optional[str]
    posted_at: Optional[datetime]
    expires_at: Optional[datetime]
    status: str
    required_skills: Optional[list]
    preferred_skills: Optional[list]
    employment_type: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class JobSearchRequest(BaseModel):
    query: Optional[str] = None
    location: Optional[str] = None
    min_experience: Optional[float] = None
    max_experience: Optional[float] = None
    min_salary: Optional[float] = None
    max_salary: Optional[float] = None
    work_mode: Optional[str] = None
    source_id: Optional[str] = None
    page: int = Field(1, ge=1)
    per_page: int = Field(20, ge=1, le=100)


class JobImportRequest(BaseModel):
    url: str


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------
class VerificationResponse(BaseModel):
    id: str
    job_id: str
    score: int
    status: str
    evidence: Optional[dict]
    warning_flags: Optional[list]
    missing_evidence: Optional[list]
    checked_at: datetime
    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------
class MatchResponse(BaseModel):
    id: str
    job_id: str
    score: float
    matching_skills: Optional[list]
    missing_skills: Optional[list]
    explanation: Optional[dict]
    recommendation: str
    created_at: datetime
    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
class ApplicationResponse(BaseModel):
    id: str
    job_id: str
    status: str
    applied_at: Optional[datetime]
    submission_confirmed: bool
    recruiter_email: Optional[str]
    follow_up_at: Optional[datetime]
    next_action: Optional[str]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class ApplicationStatusUpdate(BaseModel):
    status: str
    notes: Optional[str] = None


class ApplicationNoteCreate(BaseModel):
    notes: str


class FollowUpUpdate(BaseModel):
    follow_up_at: datetime
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Automation Rules
# ---------------------------------------------------------------------------
class AutomationRuleUpdate(BaseModel):
    enabled: Optional[bool] = None
    min_match_score: Optional[float] = Field(None, ge=0, le=100)
    min_verification_score: Optional[int] = Field(None, ge=0, le=100)
    daily_application_limit: Optional[int] = Field(None, ge=1, le=50)
    allowed_titles: Optional[list[str]] = None
    allowed_locations: Optional[list[str]] = None
    excluded_companies: Optional[list[str]] = None
    salary_preferences: Optional[dict] = None
    allowed_sources: Optional[list[str]] = None


class AutomationRuleResponse(AutomationRuleUpdate):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
class NotificationResponse(BaseModel):
    id: str
    title: str
    message: str
    notification_type: str
    read_at: Optional[datetime]
    action_url: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
class DashboardStats(BaseModel):
    total_jobs_discovered: int
    verified_jobs: int
    strong_matches: int
    applications_submitted: int
    interviews_scheduled: int
    offers_received: int
    application_success_rate: float


# ---------------------------------------------------------------------------
# Interviews
# ---------------------------------------------------------------------------
class InterviewCreate(BaseModel):
    application_id: str
    interview_type: str
    scheduled_at: Optional[datetime] = None
    meeting_url: Optional[str] = None
    interviewer: Optional[str] = None
    notes: Optional[str] = None


class InterviewResponse(InterviewCreate):
    id: str
    status: str
    feedback: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# AI Assistant
# ---------------------------------------------------------------------------
class AssistantMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class AssistantChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class AssistantChatResponse(BaseModel):
    conversation_id: str
    reply: str
    suggested_actions: Optional[list[str]] = None
