"""Household schemas. Spec Section 49.2."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class HouseholdUpdate(BaseModel):
    city: str | None = Field(default=None, max_length=100)
    lat: Decimal | None = Field(default=None, ge=-90, le=90)
    lon: Decimal | None = Field(default=None, ge=-180, le=180)
    floor_number: int | None = Field(default=None, ge=0, le=200)
    building_type: str | None = Field(default=None, pattern="^(apartment|house|office|other)$")
    ventilation_type: str | None = Field(default=None, pattern="^(ac|fan|natural|mixed)$")

class HouseholdResponse(BaseModel):
    id: UUID; user_id: UUID; city: str | None
    lat: Decimal | None; lon: Decimal | None; floor_number: int | None
    building_type: str | None; ventilation_type: str | None
    created_at: datetime; updated_at: datetime
    model_config = {"from_attributes": True}

class HouseholdMemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    age_group: str = Field(pattern="^(infant|child|adult|elderly)$")
    sensitive_conditions: List[str] = Field(default_factory=list)
    @field_validator("sensitive_conditions")
    @classmethod
    def validate_conditions(cls, v):
        allowed = {"asthma","copd","cardiovascular","pregnancy","diabetes","none"}
        for c in v:
            if c not in allowed: raise ValueError(f"Unknown: {c}")
        return v

class HouseholdMemberUpdate(BaseModel):
    name: str | None = None; age_group: str | None = None
    sensitive_conditions: List[str] | None = None

class HouseholdMemberResponse(BaseModel):
    id: UUID; household_id: UUID; name: str; age_group: str
    sensitive_conditions: List[str]; created_at: datetime
    model_config = {"from_attributes": True}

class SavedPlaceCreate(BaseModel):
    label: str = Field(pattern="^(home|work|school|other)$")
    lat: Decimal = Field(ge=-90, le=90); lon: Decimal = Field(ge=-180, le=180)

class SavedPlaceResponse(BaseModel):
    id: UUID; household_id: UUID; label: str; lat: Decimal; lon: Decimal; created_at: datetime
    model_config = {"from_attributes": True}

class HomeDeviceCreate(BaseModel):
    device_type: str = Field(pattern="^(air_purifier|ac_with_filter|exhaust_fan|other)$")
    brand_model: str | None = None; cadr_m3_per_hr: Decimal | None = None
    room_area_m2: Decimal | None = None

class HomeDeviceResponse(BaseModel):
    id: UUID; household_id: UUID; device_type: str; brand_model: str | None
    cadr_m3_per_hr: Decimal | None; room_area_m2: Decimal | None; created_at: datetime
    model_config = {"from_attributes": True}

class MobilityProfileCreate(BaseModel):
    commute_mode: str = Field(pattern="^(walk|cycle|auto|bus|metro|car|bike|wfh)$")
    commute_duration_min: int | None = Field(default=None, ge=0, le=600)
    owns_vehicle: bool = False; vehicle_type: str | None = None

class MobilityProfileResponse(BaseModel):
    id: UUID; household_id: UUID; commute_mode: str; commute_duration_min: int | None
    owns_vehicle: bool; vehicle_type: str | None; created_at: datetime
    model_config = {"from_attributes": True}
