"""NASA FIRMS fire data connector. Spec Section 25.3."""
from __future__ import annotations
import csv, io, httpx, structlog
from app.config.settings import get_settings
logger = structlog.get_logger(__name__)
settings = get_settings()
BASE = "https://firms.modaps.eosdis.nasa.gov"

class FIRMSConnector:
    async def fetch_fires_near(self, lat: float, lon: float, radius_km: int = 100, days: int = 1) -> list[dict]:
        if not settings.nasa_firms_api_key:
            logger.warning("firms_no_key"); return []
        d = radius_km/111.0
        area = f"{lon-d:.4f},{lat-d:.4f},{lon+d:.4f},{lat+d:.4f}"
        url = f"{BASE}/api/area/csv/{settings.nasa_firms_api_key}/VIIRS_SNPP_NRT/{area}/{days}"
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(url); r.raise_for_status(); return self._parse(r.text)
        except Exception as e:
            logger.error("firms_error", error=str(e)); return []

    def _parse(self, text: str) -> list[dict]:
        out = []
        try:
            for row in csv.DictReader(io.StringIO(text)):
                try:
                    out.append({"lat":float(row.get("latitude",0)),"lon":float(row.get("longitude",0)),
                        "confidence":row.get("confidence",""),"acq_date":row.get("acq_date",""),
                        "frp":float(row.get("frp",0))})
                except: pass
        except: pass
        return out
