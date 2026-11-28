from datetime import datetime
from enum import IntEnum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class AQIStageEnum(IntEnum):
    GOOD = 1
    SATISFACTORY = 2
    MODERATE = 3
    POOR = 4
    VERY_POOR = 5
    SEVERE = 6


class PollutantReading(BaseModel):
    value: float
    unit: str = "ug/m3"
    sub_index: Optional[int] = None


class AQICurrentResponse(BaseModel):
    naqi: int
    stage: int  # 1-6
    stage_label: str
    dominant_pollutant: Optional[str] = None
    pollutants: Dict[str, float] = {}
    station_id: Optional[str] = None
    station_name: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    timestamp: Optional[datetime] = None
    quality_flag: int = 0  # 0=clean, 1=estimated, 2=stale, 3=failed
    is_stale: bool = False


class AQIStageResponse(BaseModel):
    stage: int
    label: str
    health_advice: str
    color_hex: str
    outdoor_activity: str  # SAFE / CAUTION / AVOID
    mask_recommendation: str
    vulnerable_advice: str
    aqi_range: str


class ForecastHour(BaseModel):
    hour: int  # 0-23
    naqi: int
    stage: int
    dominant_pollutant: Optional[str] = None


class AQIForecastResponse(BaseModel):
    forecast_date: str  # ISO date
    hourly: List[ForecastHour]
    generated_at: datetime


class NearbyStationResponse(BaseModel):
    station_id: str
    name: str
    lat: float
    lon: float
    distance_km: float
    naqi: Optional[int] = None
    last_updated: Optional[datetime] = None
    source: str  # openaq, cpcb


class AQIStageQuery(BaseModel):
    naqi: int = Field(..., ge=0, le=999)
