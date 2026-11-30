"""Users router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_super_admin
from app.repositories.user_repository import InvitationRepository, UserRepository
from app.schemas.auth import (
    InvitationCreate,
    InvitationResponse,
    MessageResponse,
    UserResponse,
    UserUpdate,
)
from app.services.auth_service import AuthService

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_me(current_user=Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_me(data: UserUpdate, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    updates = data.model_dump(exclude_none=True)
    if updates:
        updated = await repo.update(current_user.id, **updates)
        await db.commit()
        return updated
    return current_user


@router.delete("/me", response_model=MessageResponse)
async def delete_me(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    await repo.soft_delete(current_user.id)
    await db.commit()
    return MessageResponse(message="Account scheduled for deletion.")


@router.post("/invitations", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def create_invitation(data: InvitationCreate, current_user=Depends(require_super_admin), db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    token, inv = await svc.create_invitation(current_user.id, data.email)
    resp = InvitationResponse.model_validate(inv)
    resp.invitation_token = token
    return resp


@router.get("/invitations", response_model=list[InvitationResponse])
async def list_invitations(current_user=Depends(require_super_admin), db: AsyncSession = Depends(get_db)):
    repo = InvitationRepository(db)
    invitations = await repo.list_by_inviter(current_user.id)
    return [InvitationResponse.model_validate(i) for i in invitations]
