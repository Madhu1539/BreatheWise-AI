"""Places/geocoding endpoint. Spec Section 29.1."""

from uuid import UUID

import httpx
import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from app.security.auth import get_current_user_id
from app.security.rate_limiter import RATE_LIMITS, limiter

router = APIRouter()
logger = structlog.get_logger(__name__)
NOMINATIM = "https://nominatim.openstreetmap.org/search"
UA = "BreatheWiseAI/1.1 (contact@breathewise.ai)"


class PlaceResult(BaseModel):
    display_name: str
    lat: float
    lon: float
    place_id: int
    type: str | None = None
    importance: float | None = None


@router.get("/search", response_model=list[PlaceResult])
@limiter.limit(RATE_LIMITS["geocode"])
async def search_places(
    request: Request,
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=5, ge=1, le=10),
    countrycodes: str = Query(default="in", max_length=20, pattern=r"^[a-zA-Z,]+$"),
    _uid: UUID = Depends(get_current_user_id),
):
    try:
        async with httpx.AsyncClient(timeout=10.0) as c:
            r = await c.get(
                NOMINATIM,
                params={
                    "q": q,
                    "format": "json",
                    "limit": limit,
                    "countrycodes": countrycodes,
                    "addressdetails": 0,
                },
                headers={"User-Agent": UA},
            )
            r.raise_for_status()
            return [
                PlaceResult(
                    display_name=i["display_name"],
                    lat=float(i["lat"]),
                    lon=float(i["lon"]),
                    place_id=i.get("place_id", 0),
                    type=i.get("type"),
                    importance=i.get("importance"),
                )
                for i in r.json()
            ]
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "Geocoding timeout.") from exc
    except Exception as e:
        logger.error("nominatim_error", error=str(e))
        raise HTTPException(502, "Geocoding error.") from e
