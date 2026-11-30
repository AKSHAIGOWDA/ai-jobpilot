"""
Authentication & Invitation Service.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models import User
from app.repositories.user_repository import (
    InvitationRepository,
    PasswordResetRepository,
    UserRepository,
)
from app.schemas.auth import (
    InvitationCreate,
    PasswordReset,
    PasswordResetRequest,
    UserCreate,
    UserLogin,
)


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.inv_repo = InvitationRepository(db)
        self.reset_repo = PasswordResetRepository(db)

    async def register(self, data: UserCreate) -> User:
        # Validate invitation
        token_hash = hash_token(data.invitation_token)
        invitation = await self.inv_repo.get_by_token_hash(token_hash)
        if not invitation:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired invitation token",
            )
        if invitation.email.lower() != data.email.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation email does not match registration email",
            )

        # Check duplicate
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            )

        # Create user
        user = await self.user_repo.create(
            email=data.email,
            full_name=data.full_name,
            password_hash=hash_password(data.password),
            role="USER",
        )

        # Create empty profile
        from app.models import CandidateProfile
        profile = CandidateProfile(user_id=user.id)
        self.db.add(profile)

        # Mark invitation accepted
        await self.inv_repo.mark_accepted(invitation.id)
        await self.db.commit()

        # Audit
        await self._audit(user.id, "user.registered", "user", user.id)
        return user

    async def login(self, data: UserLogin) -> dict:
        user = await self.user_repo.get_by_email(data.email)
        if not user or not verify_password(data.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account has been disabled",
            )
        await self._audit(user.id, "user.login", "user", user.id)
        return {
            "access_token": create_access_token(user.id, user.role),
            "refresh_token": create_refresh_token(user.id),
            "user": user,
        }

    async def refresh(self, refresh_token: str) -> dict:
        from jose import JWTError
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") != "refresh":
                raise ValueError
            user_id = payload.get("sub")
        except (JWTError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            )
        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return {
            "access_token": create_access_token(user.id, user.role),
            "refresh_token": create_refresh_token(user.id),
            "user": user,
        }

    async def request_password_reset(self, data: PasswordResetRequest) -> str:
        """Returns the raw token (to be sent via email). Returns generic message regardless."""
        user = await self.user_repo.get_by_email(data.email)
        if not user:
            # Don't reveal whether email exists
            return ""
        token = generate_secure_token()
        token_hash = hash_token(token)
        await self.reset_repo.create(user.id, token_hash)
        await self.db.commit()
        return token

    async def reset_password(self, data: PasswordReset) -> None:
        token_hash = hash_token(data.token)
        reset_token = await self.reset_repo.get_valid(token_hash)
        if not reset_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token",
            )
        await self.user_repo.update(reset_token.user_id, password_hash=hash_password(data.new_password))
        await self.reset_repo.mark_used(reset_token.id)
        await self.db.commit()
        await self._audit(reset_token.user_id, "user.password_reset", "user", reset_token.user_id)

    async def verify_email(self, user_id: str) -> None:
        await self.user_repo.update(user_id, email_verified=True)
        await self.db.commit()

    async def create_invitation(self, inviter_id: str, email: str) -> tuple[str, object]:
        """Returns (raw_token, invitation)."""
        # Check not already a user
        existing = await self.user_repo.get_by_email(email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists",
            )
        token = generate_secure_token()
        token_hash = hash_token(token)
        inv = await self.inv_repo.create(email, token_hash, inviter_id, settings.INVITATION_EXPIRE_HOURS)
        await self.db.commit()
        await self._audit(inviter_id, "invitation.created", "invitation", inv.id, {"invited_email": email})
        return token, inv

    async def _audit(self, user_id: str, action: str, entity_type: str, entity_id: str, metadata: dict = None) -> None:
        from app.models import AuditLog
        log = AuditLog(user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id, metadata=metadata or {})
        self.db.add(log)
