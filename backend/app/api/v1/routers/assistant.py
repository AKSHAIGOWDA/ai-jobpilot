"""AI Career Assistant router."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.integrations.ai_service import get_ai_service
from app.schemas.jobs import AssistantChatRequest, AssistantChatResponse

router = APIRouter()


@router.post("/chat", response_model=AssistantChatResponse)
async def chat(
    data: AssistantChatRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Build context from user data
    from app.models import Application, JobMatch
    apps_result = await db.execute(
        select(Application).where(Application.user_id == current_user.id).limit(20)
    )
    apps = [{"status": a.status, "follow_up_overdue": False} for a in apps_result.scalars().all()]

    matches_result = await db.execute(
        select(JobMatch).where(
            JobMatch.user_id == current_user.id,
            JobMatch.recommendation == "STRONG_MATCH"
        ).limit(5)
    )
    strong_matches = matches_result.scalars().all()

    context = {
        "user_name": current_user.full_name,
        "applications": apps,
        "strong_matches": len(strong_matches),
    }

    ai = get_ai_service()
    reply = await ai.chat(data.message, context)

    # Store conversation (simplified — Phase 6 adds full conversation history)
    import uuid
    conversation_id = data.conversation_id or str(uuid.uuid4())

    return AssistantChatResponse(
        conversation_id=conversation_id,
        reply=reply,
        suggested_actions=["View my matches", "Check applications", "Prepare for interview"],
    )
