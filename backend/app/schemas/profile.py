"""
Pydantic schemas for Candidate Profile, Skills, Resume.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl


class SkillResponse(BaseModel):
    id: str
    name: str
    category: Optional[str]
    model_config = {"from_attributes": True}


class CandidateSkillCreate(BaseModel):
    skill_id: str
    proficiency: Optional[str] = Field(None, pattern="^(beginner|intermediate|advanced|expert)$")
    years_experience: Optional[float] = Field(None, ge=0, le=50)


class CandidateSkillResponse(BaseModel):
    id: str
    skill: SkillResponse
    proficiency: Optional[str]
    years_experience: Optional[float]
    model_config = {"from_attributes": True}


class EmploymentHistoryCreate(BaseModel):
    company: str = Field(..., min_length=1, max_length=255)
    designation: str = Field(..., min_length=1, max_length=255)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: bool = False
    description: Optional[str] = None
    technologies: Optional[list[str]] = None


class EmploymentHistoryResponse(EmploymentHistoryCreate):
    id: str
    model_config = {"from_attributes": True}


class EducationCreate(BaseModel):
    institution: str = Field(..., min_length=1)
    qualification: str = Field(..., min_length=1)
    field_of_study: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    grade: Optional[str] = None


class EducationResponse(EducationCreate):
    id: str
    model_config = {"from_attributes": True}


class CandidateProfileUpdate(BaseModel):
    phone: Optional[str] = None
    location: Optional[str] = None
    summary: Optional[str] = None
    total_experience: Optional[float] = Field(None, ge=0, le=50)
    current_designation: Optional[str] = None
    current_company: Optional[str] = None
    current_salary: Optional[float] = Field(None, ge=0)
    expected_salary: Optional[float] = Field(None, ge=0)
    notice_period: Optional[str] = None
    preferred_work_mode: Optional[list[str]] = None
    preferred_locations: Optional[list[str]] = None
    portfolio_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    job_preferences: Optional[dict] = None


class CandidateProfileResponse(CandidateProfileUpdate):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class ResumeResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    is_master: bool
    parse_status: str
    created_at: datetime
    model_config = {"from_attributes": True}
