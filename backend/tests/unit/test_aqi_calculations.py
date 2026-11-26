"""Unit tests for CPCB NAQI calculations and breakpoint interpolation.
Validates implementation against CPCB National AQI guidelines (2014).
"""
from __future__ import annotations
import pytest
from app.data_ingestion.aqi import compute_sub_index, compute_naqi, get_naqi_category

class TestSubIndexCalculations:
    def test_pm25_good_range(self):
        # 15 ug/m3 -> 25 AQI (Good)
        si = compute_sub_index(15.0, "pm25")
        assert si is not None
        assert 0 <= si <= 50

    def test_pm25_moderate_range(self):
        # 75 ug/m3 -> between 101 and 200 (Moderate)
        si = compute_sub_index(75.0, "pm25")
        assert si is not None
        assert 101 <= si <= 200

    def test_pm25_severe_range(self):
        # 300 ug/m3 -> between 401 and 500 (Severe)
        si = compute_sub_index(300.0, "pm25")
        assert si is not None
        assert 401 <= si <= 500

    def test_pm10_breakpoint(self):
        # 75 ug/m3 -> 75 AQI (Satisfactory: 51-100)
        si = compute_sub_index(75.0, "pm10")
        assert si is not None
        assert 51 <= si <= 100

    def test_no2_sub_index(self):
        # 60 ug/m3 -> Satisfactory
        si = compute_sub_index(60.0, "no2")
        assert si is not None
        assert 51 <= si <= 100

    def test_zero_concentration(self):
        si = compute_sub_index(0.0, "pm25")
        assert si == 0

    def test_beyond_max_breakpoint(self):
        # Concentration above max breakpoint returns 500 cap
        si = compute_sub_index(800.0, "pm25")
        assert si == 500

    def test_unknown_pollutant(self):
        si = compute_sub_index(50.0, "unknown_gas")
        assert si == 500  # Fallback for > 0

class TestNAQIOverall:
    def test_dominant_pollutant_selection(self):
        # PM2.5 = 150 (Severe/Poor), PM10 = 50 (Good) -> max should be PM2.5
        naqi, category, si = compute_naqi(pm25=110.0, pm10=40.0)
        assert naqi is not None
        assert category in ("Poor", "Very Poor")
        assert si["pm25"] > si["pm10"]

    def test_all_none_returns_none(self):
        naqi, category, si = compute_naqi()
        assert naqi is None
        assert category is None
        assert len(si) == 0

    def test_category_labels(self):
        assert get_naqi_category(25) == "Good"
        assert get_naqi_category(75) == "Satisfactory"
        assert get_naqi_category(150) == "Moderate"
        assert get_naqi_category(250) == "Poor"
        assert get_naqi_category(350) == "Very Poor"
        assert get_naqi_category(450) == "Severe"
