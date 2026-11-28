"""Indoor air quality service — computes indoor PM2.5 and purifier recommendations."""

from __future__ import annotations

from dataclasses import dataclass

from app.impact_engine.indoor_model import (
    IndoorModel,
    IndoorModelInput,
    compute_indoor_pm25,
)


@dataclass
class PurifierRecommendation:
    cadr_required_cfm: float
    room_volume_m3: float
    note: str


@dataclass
class IndoorRecommendation:
    title: str
    description: str
    priority: int = 1  # 1=high, 2=medium, 3=low


@dataclass
class IndoorAnalysis:
    indoor_pm25: float
    outdoor_pm25: float
    infiltration_factor: float
    purifier_recommendation: PurifierRecommendation | None
    recommendations: list[IndoorRecommendation]


STAGE_THRESHOLDS = {1: 15.0, 2: 30.0, 3: 60.0, 4: 90.0, 5: 120.0, 6: 999.0}


class IndoorService:
    """Calculates indoor exposure and actionable recommendations."""

    def __init__(self):
        self._model = IndoorModel()

    async def analyse(
        self,
        outdoor_pm25: float,
        naqi: int,
        household_size: int = 2,
        home_type: str = "apartment",
        ventilation: str = "mixed",
        has_purifier: bool = False,
        purifier_cadr_cfm: float = 0.0,
        room_volume_m3: float = 50.0,
        air_changes_per_hour: float = 0.5,
        params: dict | None = None,
    ) -> IndoorAnalysis:
        if params:
            vent_map = {"sealed": "ac", "mechanical": "ac", "mixed": "mixed", "natural": "natural"}
            cadr_m3h = purifier_cadr_cfm * 1.699 if purifier_cadr_cfm > 0 else None
            im_out = compute_indoor_pm25(
                IndoorModelInput(
                    outdoor_pm25=outdoor_pm25,
                    ventilation_type=vent_map.get(ventilation, "mixed"),
                    has_purifier=has_purifier,
                    cadr_m3_per_hr=cadr_m3h,
                    room_volume_m3=room_volume_m3,
                ),
                params,
            )
            infiltration = im_out.indoor_outdoor_ratio
            indoor_pm25 = im_out.indoor_pm25
        else:
            infiltration = self._model.compute_infiltration_factor(
                home_type=home_type,
                ventilation=ventilation,
                air_changes_per_hour=air_changes_per_hour,
            )
            indoor_pm25 = self._model.compute_indoor_pm25(
                outdoor_pm25=outdoor_pm25,
                infiltration_factor=infiltration,
                has_purifier=has_purifier,
                purifier_cadr_cfm=purifier_cadr_cfm,
                room_volume_m3=room_volume_m3,
            )

        purifier_rec = self._get_purifier_recommendation(
            indoor_pm25=indoor_pm25,
            outdoor_pm25=outdoor_pm25,
            room_volume_m3=room_volume_m3,
        )

        recs = self._build_recommendations(
            indoor_pm25=indoor_pm25,
            naqi=naqi,
            has_purifier=has_purifier,
            ventilation=ventilation,
            home_type=home_type,
        )

        return IndoorAnalysis(
            indoor_pm25=round(indoor_pm25, 2),
            outdoor_pm25=round(outdoor_pm25, 2),
            infiltration_factor=round(infiltration, 3),
            purifier_recommendation=purifier_rec,
            recommendations=recs,
        )

    def _get_purifier_recommendation(
        self,
        indoor_pm25: float,
        outdoor_pm25: float,
        room_volume_m3: float,
    ) -> PurifierRecommendation | None:
        if indoor_pm25 < 15.0:
            return None
        cadr_cfm = room_volume_m3 * 35.3147 * 5 / 60
        note = (
            f"For a room of {room_volume_m3:.0f} m³ with indoor PM2.5 of "
            f"{indoor_pm25:.1f} µg/m³, we recommend a purifier with at least "
            f"{cadr_cfm:.0f} CFM CADR. Look for HEPA H13+ grade."
        )
        return PurifierRecommendation(
            cadr_required_cfm=round(cadr_cfm, 1),
            room_volume_m3=room_volume_m3,
            note=note,
        )

    def _build_recommendations(
        self,
        indoor_pm25: float,
        naqi: int,
        has_purifier: bool,
        ventilation: str,
        home_type: str,
    ) -> list[IndoorRecommendation]:
        recs: list[IndoorRecommendation] = []
        if indoor_pm25 > 60:
            recs.append(
                IndoorRecommendation(
                    title="Keep Windows Closed",
                    description="Outdoor AQI is high. Keep windows and doors sealed to prevent infiltration.",
                    priority=1,
                )
            )
        if not has_purifier and indoor_pm25 > 35:
            recs.append(
                IndoorRecommendation(
                    title="Use an Air Purifier",
                    description="Install a HEPA air purifier to reduce indoor PM2.5 by up to 90%.",
                    priority=1,
                )
            )
        if naqi > 200:
            recs.append(
                IndoorRecommendation(
                    title="Avoid Cooking with Solid Fuels",
                    description="Biomass or coal cooking adds PM2.5 indoors. Use LPG or electric stove.",
                    priority=2,
                )
            )
        if ventilation == "natural" and naqi > 150:
            recs.append(
                IndoorRecommendation(
                    title="Seal Air Gaps",
                    description="Use door draft stoppers and window seals to reduce outdoor air infiltration.",
                    priority=2,
                )
            )
        recs.append(
            IndoorRecommendation(
                title="Avoid Indoor Smoking",
                description="Tobacco smoke elevates indoor PM2.5 to 200–600 µg/m³.",
                priority=3,
            )
        )
        return recs


indoor_service = IndoorService()


def get_indoor_service() -> IndoorService:
    return indoor_service
