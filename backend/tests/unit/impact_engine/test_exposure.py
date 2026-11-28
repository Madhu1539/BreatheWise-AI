"""Impact Engine unit tests — exposure, indoor PM2.5, emission savings."""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MOCK_PARAMS = {
    "mask_n95_filtration_efficiency": 0.95,
    "infiltration_apartment_mixed": 0.35,
    "purifier_efficiency": 0.90,
    "pm25_health_coefficient": 0.012,
    "emission_ev_reduction_factor": 0.72,
    "emission_tree_absorption_kg_year": 21.0,
    "baseline_indoor_pm25_ratio": 0.5,
    "acph_apartment": 0.5,
}


# ---------------------------------------------------------------------------
# Exposure tests
# ---------------------------------------------------------------------------


class TestComputeExposure:
    """Tests for exposure.compute_exposure()."""

    def test_good_aqi_low_exposure(self):
        from app.impact_engine.exposure import compute_exposure

        result = compute_exposure(outdoor_pm25=10.0, duration_hours=8, params=MOCK_PARAMS)
        assert result.total_exposure_ug_m3_h > 0
        assert result.total_exposure_ug_m3_h < 100

    def test_severe_aqi_high_exposure(self):
        from app.impact_engine.exposure import compute_exposure

        result = compute_exposure(outdoor_pm25=350.0, duration_hours=8, params=MOCK_PARAMS)
        assert result.total_exposure_ug_m3_h > 500

    def test_mask_reduces_exposure(self):
        from app.impact_engine.exposure import compute_exposure

        without_mask = compute_exposure(
            outdoor_pm25=200.0, duration_hours=4, params=MOCK_PARAMS, wearing_mask=False
        )
        with_mask = compute_exposure(
            outdoor_pm25=200.0, duration_hours=4, params=MOCK_PARAMS, wearing_mask=True
        )
        # N95 at 95% filtration should reduce exposure by ~95%
        assert with_mask.total_exposure_ug_m3_h < without_mask.total_exposure_ug_m3_h * 0.15

    def test_zero_duration_zero_exposure(self):
        from app.impact_engine.exposure import compute_exposure

        result = compute_exposure(outdoor_pm25=200.0, duration_hours=0, params=MOCK_PARAMS)
        assert result.total_exposure_ug_m3_h == 0.0

    def test_indoor_time_reduces_outdoor_exposure(self):
        from app.impact_engine.exposure import compute_exposure

        all_outdoor = compute_exposure(
            outdoor_pm25=200.0, duration_hours=8, params=MOCK_PARAMS, indoor_fraction=0.0
        )
        all_indoor = compute_exposure(
            outdoor_pm25=200.0, duration_hours=8, params=MOCK_PARAMS, indoor_fraction=1.0
        )
        assert all_indoor.total_exposure_ug_m3_h < all_outdoor.total_exposure_ug_m3_h


# ---------------------------------------------------------------------------
# Indoor PM2.5 tests
# ---------------------------------------------------------------------------


class TestComputeIndoorPM25:
    """Tests for indoor_model.IndoorModel.compute_indoor_pm25()."""

    def _get_model(self):
        from app.impact_engine.indoor_model import IndoorModel

        return IndoorModel()

    def test_basic_infiltration(self):
        model = self._get_model()
        indoor = model.compute_indoor_pm25(
            outdoor_pm25=100.0,
            infiltration_factor=0.35,
            has_purifier=False,
            purifier_cadr_cfm=0,
            room_volume_m3=50.0,
        )
        # Without purifier, indoor should be ~35% of outdoor
        assert 30 <= indoor <= 40

    def test_purifier_reduces_indoor(self):
        model = self._get_model()
        without = model.compute_indoor_pm25(100.0, 0.35, False, 0, 50.0)
        with_purifier = model.compute_indoor_pm25(100.0, 0.35, True, 200.0, 50.0)
        assert with_purifier < without

    def test_infiltration_range_valid(self):
        model = self._get_model()
        for home_type in ("apartment", "house", "villa"):
            for ventilation in ("natural", "mechanical", "mixed", "sealed"):
                factor = model.compute_infiltration_factor(home_type, ventilation)
                assert 0.0 <= factor <= 1.0, f"factor={factor} for {home_type}/{ventilation}"

    def test_outdoor_zero_means_indoor_zero(self):
        model = self._get_model()
        indoor = model.compute_indoor_pm25(0.0, 0.35, False, 0, 50.0)
        assert indoor == 0.0


# ---------------------------------------------------------------------------
# Emission savings tests
# ---------------------------------------------------------------------------


class TestComputeEmissionSavings:
    """Tests for emissions.compute_emission_savings()."""

    def test_ev_saves_emissions(self):
        from app.impact_engine.emissions import compute_emission_savings

        result = compute_emission_savings(
            action_code="EV_COMMUTE",
            commute_km_per_day=20.0,
            params=MOCK_PARAMS,
        )
        assert result.co2_saved_kg_year > 0
        assert result.pm25_saved_ug_m3_annual >= 0

    def test_tree_planting_saves_co2(self):
        from app.impact_engine.emissions import compute_emission_savings

        result = compute_emission_savings(
            action_code="PLANT_TREES",
            num_trees=10,
            params=MOCK_PARAMS,
        )
        # 10 trees × 21 kg/year = 210 kg
        assert abs(result.co2_saved_kg_year - 210.0) < 1.0

    def test_unknown_action_returns_zero(self):
        from app.impact_engine.emissions import compute_emission_savings

        result = compute_emission_savings(
            action_code="UNKNOWN_ACTION",
            params=MOCK_PARAMS,
        )
        assert result.co2_saved_kg_year == 0.0

    def test_params_sourced_from_db_not_hardcoded(self):
        """Verify emissions uses params dict, not hardcoded values."""
        from app.impact_engine.emissions import compute_emission_savings

        custom_params = {**MOCK_PARAMS, "emission_tree_absorption_kg_year": 50.0}
        result = compute_emission_savings("PLANT_TREES", num_trees=1, params=custom_params)
        assert abs(result.co2_saved_kg_year - 50.0) < 0.1


# ---------------------------------------------------------------------------
# Safety service tests
# ---------------------------------------------------------------------------


class TestSafetyService:
    def test_emergency_chest_pain(self):
        from app.services.safety_service import SafetyLevel, safety_service

        result = safety_service.check("I have chest pain and can't breathe")
        assert result.level == SafetyLevel.EMERGENCY
        assert result.should_block is True

    def test_safe_query(self):
        from app.services.safety_service import SafetyLevel, safety_service

        result = safety_service.check("Is it safe to exercise outside today?")
        assert result.level == SafetyLevel.SAFE
        assert result.should_block is False

    def test_ood_query_blocked(self):
        from app.services.safety_service import SafetyLevel, safety_service

        result = safety_service.check("Write me a poem about pollution")
        assert result.level == SafetyLevel.BLOCKED

    def test_caution_shortness_of_breath(self):
        from app.services.safety_service import SafetyLevel, safety_service

        result = safety_service.check("I have shortness of breath when I go outside")
        assert result.level == SafetyLevel.CAUTION
        assert result.should_block is False
