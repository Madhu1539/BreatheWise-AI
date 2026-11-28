"""Plan schemas. Spec Section 49.5."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class PlanItemResponse(BaseModel):
    id: UUID
    action_id: UUID
    priority_rank: int
    rationale: str | None
    impact_estimate: dict | None
    completed_at: datetime | None
    action_title: str
    action_category: str
    action_description: str | None
    cost_tier: str | None
    effort: str | None
    model_config = {"from_attributes": True}


class PlanResponse(BaseModel):
    id: UUID
    household_id: UUID
    plan_type: str
    plan_date: date | None
    naqi_at_generation: int | None
    status: str
    generated_at: datetime
    expires_at: datetime | None
    items: list[PlanItemResponse] = []
    model_config = {"from_attributes": True}


class GeneratePlanRequest(BaseModel):
    lat: float = Field(default=28.6139, ge=-90, le=90)
    lon: float = Field(default=77.2090, ge=-180, le=180)
    plan_type: Literal["daily", "weekly"] = "daily"
