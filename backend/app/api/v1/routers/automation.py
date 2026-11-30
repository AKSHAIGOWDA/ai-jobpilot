"""Automation rules router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import AutomationRule
from app.schemas.jobs import AutomationRuleResponse, AutomationRuleUpdate

router = APIRouter()


@router.get("/rules", response_model=AutomationRuleResponse)
async def get_rules(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AutomationRule).where(AutomationRule.user_id == current_user.id))
    rule = result.scalar_one_or_none()
    if not rule:
        # Create default rules
        rule = AutomationRule(user_id=current_user.id)
        db.add(rule)
        await db.commit()
        await db.refresh(rule)
    return AutomationRuleResponse.model_validate(rule)


@router.put("/rules", response_model=AutomationRuleResponse)
async def update_rules(data: AutomationRuleUpdate, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AutomationRule).where(AutomationRule.user_id == current_user.id))
    rule = result.scalar_one_or_none()
    if not rule:
        rule = AutomationRule(user_id=current_user.id)
        db.add(rule)

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(rule, field, value)
    await db.commit()
    await db.refresh(rule)
    return AutomationRuleResponse.model_validate(rule)


@router.post("/enable", response_model=dict)
async def enable_automation(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AutomationRule).where(AutomationRule.user_id == current_user.id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Please configure automation rules first")
    rule.enabled = True
    await db.commit()
    return {"message": "Automation enabled", "daily_limit": rule.daily_application_limit}


@router.post("/disable", response_model=dict)
async def disable_automation(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AutomationRule).where(AutomationRule.user_id == current_user.id))
    rule = result.scalar_one_or_none()
    if rule:
        rule.enabled = False
        await db.commit()
    return {"message": "Automation disabled"}


@router.get("/logs", response_model=list[dict])
async def get_automation_logs(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    from app.models import BackgroundTask
    result = await db.execute(
        select(BackgroundTask)
        .where(BackgroundTask.user_id == current_user.id, BackgroundTask.task_type.like("automation%"))
        .order_by(BackgroundTask.created_at.desc())
        .limit(50)
    )
    tasks = result.scalars().all()
    return [
        {
            "id": t.id,
            "task_type": t.task_type,
            "status": t.status,
            "started_at": t.started_at,
            "completed_at": t.completed_at,
            "error_message": t.error_message,
        }
        for t in tasks
    ]
