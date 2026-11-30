"""Phase 1 Integration Tests: Auth, Invitations, User Isolation, Profile, Resumes."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import CandidateProfile, User


async def _create_user(email: str, role: str = "USER", password: str = "TestPass123!") -> User:
    async with AsyncSessionLocal() as db:
        user = User(
            email=email,
            full_name=email.split("@")[0].title(),
            password_hash=hash_password(password),
            role=role,
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        await db.flush()
        db.add(CandidateProfile(user_id=user.id))
        await db.commit()
        await db.refresh(user)
        return user


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["app"] == "AI JobPilot"


@pytest.mark.asyncio
async def test_invitation_only_registration_and_login(client: AsyncClient):
    # Create super admin
    await _create_user("admin@jobpilot.dev", role="SUPER_ADMIN")

    # Login as super admin
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "admin@jobpilot.dev",
        "password": "TestPass123!",
    })
    assert login_resp.status_code == 200

    # Create invitation via service (since router doesn't expose raw token in prod)
    async with AsyncSessionLocal() as db:
        from app.services.auth_service import AuthService
        from app.repositories.user_repository import UserRepository
        admin = await UserRepository(db).get_by_email("admin@jobpilot.dev")
        svc = AuthService(db)
        raw_token, inv = await svc.create_invitation(admin.id, "friend@example.com")

    # Registration without valid token fails
    bad_reg = await client.post("/api/v1/auth/register", json={
        "email": "friend@example.com",
        "full_name": "Friend One",
        "password": "Password123!",
        "invitation_token": "invalid-token",
    })
    assert bad_reg.status_code == 400

    # Registration with mismatched email fails
    mismatch_reg = await client.post("/api/v1/auth/register", json={
        "email": "other@example.com",
        "full_name": "Other User",
        "password": "Password123!",
        "invitation_token": raw_token,
    })
    assert mismatch_reg.status_code == 400

    # Valid registration succeeds
    good_reg = await client.post("/api/v1/auth/register", json={
        "email": "friend@example.com",
        "full_name": "Friend One",
        "password": "Password123!",
        "invitation_token": raw_token,
    })
    assert good_reg.status_code == 201
    assert good_reg.json()["email"] == "friend@example.com"
    assert good_reg.json()["role"] == "USER"

    # Reusing the same invitation token fails
    reuse_reg = await client.post("/api/v1/auth/register", json={
        "email": "friend@example.com",
        "full_name": "Friend One",
        "password": "Password123!",
        "invitation_token": raw_token,
    })
    assert reuse_reg.status_code == 400


@pytest.mark.asyncio
async def test_user_profile_and_tenant_isolation(client: AsyncClient):
    await _create_user("user1@example.com")
    await _create_user("user2@example.com")

    # Login as user1
    resp1 = await client.post("/api/v1/auth/login", json={
        "email": "user1@example.com",
        "password": "TestPass123!",
    })
    assert resp1.status_code == 200

    # Update user1 profile
    upd = await client.put("/api/v1/profile", json={
        "phone": "+91-9876543210",
        "location": "Bengaluru, India",
        "total_experience": 4.5,
        "current_designation": "Data Engineer",
        "expected_salary": 2400000,
        "preferred_locations": ["Bengaluru", "Remote"],
        "preferred_work_mode": ["remote", "hybrid"],
    })
    assert upd.status_code == 200
    assert upd.json()["location"] == "Bengaluru, India"
    assert upd.json()["expected_salary"] == 2400000

    # Upload a PDF resume for user1
    upload_resp = await client.post(
        "/api/v1/profile/resumes?is_master=true",
        files={"file": ("resume.pdf", b"%PDF-1.4 fake pdf content", "application/pdf")},
    )
    assert upload_resp.status_code == 201
    resume_id = upload_resp.json()["id"]
    assert upload_resp.json()["is_master"] is True

    # Logout and login as user2
    await client.post("/api/v1/auth/logout")
    resp2 = await client.post("/api/v1/auth/login", json={
        "email": "user2@example.com",
        "password": "TestPass123!",
    })
    assert resp2.status_code == 200

    # User2 profile should NOT have user1's data
    prof2 = await client.get("/api/v1/profile")
    assert prof2.status_code == 200
    assert prof2.json()["location"] is None

    # User2 should NOT see user1's resumes or be able to delete them
    resumes2 = await client.get("/api/v1/profile/resumes")
    assert resumes2.status_code == 200
    assert len(resumes2.json()) == 0

    del_resp = await client.delete(f"/api/v1/profile/resumes/{resume_id}")
    assert del_resp.status_code == 404
