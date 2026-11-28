"""Alert service — evaluates threshold subscriptions against alert_subscriptions table."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


@dataclass
class AlertEvent:
    user_id: str
    alert_id: str
    naqi: int
    threshold: int
    station_name: str
    triggered_at: datetime
    message: str


AQI_STAGE_LABELS = {
    1: ("Good", "#10b981"),
    2: ("Satisfactory", "#84cc16"),
    3: ("Moderate", "#facc15"),
    4: ("Poor", "#f97316"),
    5: ("Very Poor", "#ef4444"),
    6: ("Severe", "#7c3aed"),
}


class AlertService:
    """Evaluates alert subscriptions against current AQI readings."""

    async def evaluate_alerts(
        self,
        db: AsyncSession,
        lat: float,
        lon: float,
        current_naqi: int,
        station_name: str,
    ) -> list[AlertEvent]:
        result = await db.execute(
            text(
                """
                SELECT a.id AS alert_id, a.user_id, a.naqi_threshold
                FROM alert_subscriptions a
                JOIN users u ON u.id = a.user_id
                WHERE a.is_active = true
                  AND a.naqi_threshold <= :naqi
                  AND ST_DWithin(
                          ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                          ST_SetSRID(ST_MakePoint(a.lon::double precision, a.lat::double precision), 4326)::geography,
                          50000
                      )
                """
            ),
            {"naqi": current_naqi, "lat": lat, "lon": lon},
        )
        rows = result.mappings().all()
        events: list[AlertEvent] = []
        stage = self._get_stage(current_naqi)
        for row in rows:
            msg = (
                f"Air quality alert: {stage} (NAQI {current_naqi}) near {station_name}. "
                f"Your threshold was set to {row['naqi_threshold']}. Please take precautions."
            )
            events.append(
                AlertEvent(
                    user_id=str(row["user_id"]),
                    alert_id=str(row["alert_id"]),
                    naqi=current_naqi,
                    threshold=row["naqi_threshold"],
                    station_name=station_name,
                    triggered_at=datetime.now(UTC),
                    message=msg,
                )
            )
        return events

    async def create_alert(
        self,
        db: AsyncSession,
        user_id: str,
        naqi_threshold: int,
        lat: float,
        lon: float,
        channel: str = "push",
        alert_type: str = "threshold",
    ) -> dict:
        result = await db.execute(
            text(
                """
                INSERT INTO alert_subscriptions (id, user_id, naqi_threshold, lat, lon, notification_channels, is_active)
                VALUES (:id, :uid, :threshold, :lat, :lon, :channels, true)
                RETURNING id, naqi_threshold, lat, lon, notification_channels, is_active, created_at
                """
            ),
            {
                "id": str(uuid.uuid4()),
                "uid": user_id,
                "threshold": naqi_threshold,
                "lat": lat,
                "lon": lon,
                "channels": [channel],
            },
        )
        await db.commit()
        row = dict(result.mappings().first())
        row["channel"] = (row.get("notification_channels") or [channel])[0]
        return row

    async def get_user_alerts(self, db: AsyncSession, user_id: str) -> list[dict]:
        result = await db.execute(
            text(
                """
                SELECT id, naqi_threshold, lat, lon, notification_channels, is_active, created_at
                FROM alert_subscriptions
                WHERE user_id = :uid
                ORDER BY created_at DESC
                """
            ),
            {"uid": user_id},
        )
        rows = []
        for r in result.mappings().all():
            d = dict(r)
            d["channel"] = (d.get("notification_channels") or ["push"])[0]
            rows.append(d)
        return rows

    async def delete_alert(self, db: AsyncSession, alert_id: str, user_id: str) -> bool:
        result = await db.execute(
            text("DELETE FROM alert_subscriptions WHERE id = :id AND user_id = :uid RETURNING id"),
            {"id": alert_id, "uid": user_id},
        )
        await db.commit()
        return result.rowcount > 0

    @staticmethod
    def _get_stage(naqi: int) -> str:
        if naqi <= 50:
            return "Good"
        if naqi <= 100:
            return "Satisfactory"
        if naqi <= 200:
            return "Moderate"
        if naqi <= 300:
            return "Poor"
        if naqi <= 400:
            return "Very Poor"
        return "Severe"


alert_service = AlertService()


def get_alert_service() -> AlertService:
    return alert_service
