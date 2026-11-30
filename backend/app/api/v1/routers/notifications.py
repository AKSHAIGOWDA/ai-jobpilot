"""Notifications router."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.repositories.job_repository import NotificationRepository
from app.schemas.jobs import NotificationResponse

router = APIRouter()


@router.get("", response_model=dict)
async def list_notifications(
    unread_only: bool = Query(False),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = NotificationRepository(db)
    items, total = await repo.list_for_user(current_user.id, unread_only=unread_only, page=page, per_page=per_page)
    return {"items": [NotificationResponse.model_validate(n) for n in items], "total": total}


@router.patch("/{notification_id}/read", response_model=dict)
async def mark_read(notification_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = NotificationRepository(db)
    await repo.mark_read(notification_id, current_user.id)
    await db.commit()
    return {"message": "Marked as read"}
