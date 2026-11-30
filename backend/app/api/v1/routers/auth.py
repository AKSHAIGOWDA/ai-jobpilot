"""Auth router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schemas.auth import (
    InvitationCreate,
    MessageResponse,
    PasswordReset,
    PasswordResetRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    user = await svc.register(data)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, response: Response, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    result = await svc.login(data)
    # Set httpOnly cookies
    response.set_cookie(
        "access_token", result["access_token"],
        httponly=True, samesite="strict", secure=False,  # secure=True in production
        max_age=30 * 60,
    )
    response.set_cookie(
        "refresh_token", result["refresh_token"],
        httponly=True, samesite="strict", secure=False,
        max_age=7 * 24 * 60 * 60,
    )
    return TokenResponse(
        access_token=result["access_token"],
        user=UserResponse.model_validate(result["user"]),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(response: Response):
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    return MessageResponse(message="Logged out successfully")


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    refresh_token: str = None,
    db: AsyncSession = Depends(get_db),
):
    from fastapi import Cookie
    svc = AuthService(db)
    result = await svc.refresh(refresh_token or "")
    response.set_cookie("access_token", result["access_token"], httponly=True, samesite="strict", max_age=30 * 60)
    return TokenResponse(access_token=result["access_token"], user=UserResponse.model_validate(result["user"]))


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(data: PasswordResetRequest, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    await svc.request_password_reset(data)
    # Always return the same message to avoid email enumeration
    return MessageResponse(message="If this email is registered, a password reset link has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(data: PasswordReset, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    await svc.reset_password(data)
    return MessageResponse(message="Password has been reset successfully.")


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    await svc.verify_email(current_user.id)
    return MessageResponse(message="Email verified.")
