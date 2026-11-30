"""
User repository — all queries scoped by user_id or admin.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Invitation, PasswordResetToken, User


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.id == user_id, User.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def create(self, email: str, full_name: str, password_hash: str, role: str = "USER") -> User:
        user = User(
            email=email.lower(),
            full_name=full_name,
            password_hash=password_hash,
            role=role,
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def update(self, user_id: str, **kwargs) -> Optional[User]:
        await self.db.execute(
            update(User)
            .where(User.id == user_id)
            .values(**kwargs, updated_at=datetime.now(timezone.utc))
        )
        return await self.get_by_id(user_id)

    async def soft_delete(self, user_id: str) -> None:
        await self.db.execute(
            update(User)
            .where(User.id == user_id)
            .values(deleted_at=datetime.now(timezone.utc), is_active=False)
        )

    async def list_all(self, page: int = 1, per_page: int = 20) -> tuple[list[User], int]:
        offset = (page - 1) * per_page
        from sqlalchemy import func
        count_result = await self.db.execute(
            select(func.count()).select_from(User).where(User.deleted_at.is_(None))
        )
        total = count_result.scalar_one()
        result = await self.db.execute(
            select(User)
            .where(User.deleted_at.is_(None))
            .offset(offset)
            .limit(per_page)
            .order_by(User.created_at.desc())
        )
        return list(result.scalars().all()), total


class InvitationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, email: str, token_hash: str, invited_by: str, expire_hours: int = 72) -> Invitation:
        inv = Invitation(
            email=email.lower(),
            token_hash=token_hash,
            invited_by=invited_by,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=expire_hours),
        )
        self.db.add(inv)
        await self.db.flush()
        return inv

    async def get_by_token_hash(self, token_hash: str) -> Optional[Invitation]:
        result = await self.db.execute(
            select(Invitation).where(
                Invitation.token_hash == token_hash,
                Invitation.accepted_at.is_(None),
                Invitation.expires_at > datetime.now(timezone.utc),
            )
        )
        return result.scalar_one_or_none()

    async def mark_accepted(self, invitation_id: str) -> None:
        await self.db.execute(
            update(Invitation)
            .where(Invitation.id == invitation_id)
            .values(accepted_at=datetime.now(timezone.utc))
        )

    async def list_by_inviter(self, user_id: str) -> list[Invitation]:
        result = await self.db.execute(
            select(Invitation)
            .where(Invitation.invited_by == user_id)
            .order_by(Invitation.created_at.desc())
        )
        return list(result.scalars().all())


class PasswordResetRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, user_id: str, token_hash: str, expire_hours: int = 2) -> PasswordResetToken:
        token = PasswordResetToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=expire_hours),
        )
        self.db.add(token)
        await self.db.flush()
        return token

    async def get_valid(self, token_hash: str) -> Optional[PasswordResetToken]:
        result = await self.db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > datetime.now(timezone.utc),
            )
        )
        return result.scalar_one_or_none()

    async def mark_used(self, token_id: str) -> None:
        await self.db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.id == token_id)
            .values(used_at=datetime.now(timezone.utc))
        )
