"""Alert subscription CRUD endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.security.auth import get_current_user
from app.services.alert_service import alert_service

router = APIRouter(prefix="/alerts", tags=["Alerts"])


class AlertCreate(BaseModel):
    naqi_threshold: int = Field(
        ..., ge=50, le=500, description="Trigger when NAQI exceeds this value"
    )
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    channel: str = Field(default="push", pattern="^(push|email|sms)$")


class AlertResponse(BaseModel):
    id: str
    naqi_threshold: int
    lat: float
    lon: float
    channel: str
    is_active: bool


@router.get("")
async def list_alerts(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all alert subscriptions for the current user."""
    alerts = await alert_service.get_user_alerts(db, str(current_user.id))
    return {"alerts": alerts, "total": len(alerts)}


@router.post("", status_code=201)
async def create_alert(
    body: AlertCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new AQI threshold alert subscription."""
    alert = await alert_service.create_alert(
        db=db,
        user_id=str(current_user.id),
        naqi_threshold=body.naqi_threshold,
        lat=body.lat,
        lon=body.lon,
        channel=body.channel,
    )
    return alert


@router.delete("/{alert_id}", status_code=204)
async def delete_alert(
    alert_id: UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an alert subscription."""
    deleted = await alert_service.delete_alert(db, str(alert_id), str(current_user.id))
    if not deleted:
        raise HTTPException(status_code=404, detail="Alert not found")
