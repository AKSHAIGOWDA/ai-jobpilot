"""Email integrations router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import Application, ApplicationStatusHistory, EmailConnection, EmailEvent
from app.services.email_service import EmailMonitoringService

router = APIRouter()


class EmailConnectRequest(BaseModel):
    provider: str = "imap"
    host: str
    username: str
    password: str


@router.post("/email/connect", response_model=dict)
async def connect_email(
    data: EmailConnectRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    svc = EmailMonitoringService(db)
    conn = await svc.connect_mailbox(
        current_user.id, data.provider, data.host, data.username, data.password
    )
    return {"connected": conn.connected, "provider": conn.provider}


@router.get("/email/status", response_model=dict)
async def email_status(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    conn = (await db.execute(
        select(EmailConnection).where(EmailConnection.user_id == current_user.id)
    )).scalar_one_or_none()
    if not conn:
        return {"connected": False, "provider": None, "last_sync_at": None}
    return {
        "connected": conn.connected,
        "provider": conn.provider,
        "last_sync_at": conn.last_sync_at,
    }


@router.post("/email/sync", response_model=dict)
async def sync_email(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    svc = EmailMonitoringService(db)
    try:
        return await svc.sync_mailbox(current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"IMAP sync failed: {e}")


@router.post("/email/events/{event_id}/approve", response_model=dict)
async def approve_email_event(event_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    event = (await db.execute(
        select(EmailEvent).where(EmailEvent.id == event_id, EmailEvent.user_id == current_user.id)
    )).scalar_one_or_none()
    if not event:
        raise HTTPException(status_code=404, detail="Email event not found")

    suggested = (event.event_metadata or {}).get("suggested_status")
    if event.application_id and suggested:
        app = (await db.execute(
            select(Application).where(Application.id == event.application_id, Application.user_id == current_user.id)
        )).scalar_one_or_none()
        if app:
            prev = app.status
            app.status = suggested
            db.add(
                ApplicationStatusHistory(
                    application_id=app.id,
                    previous_status=prev,
                    new_status=suggested,
                    source="email_user_approved",
                )
            )
    event.reviewed_by_user = True
    await db.commit()
    return {"message": "Email status update approved"}
