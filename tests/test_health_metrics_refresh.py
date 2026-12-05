"""Regression tests for refreshing cached Zepp health metrics."""
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from custom_components.zepp import coordinator as module


@pytest.mark.asyncio
async def test_cached_scores_refresh():
    coordinator = MagicMock()
    coordinator.data = {"sleep_score": 60, "spo2": 91, "breathing_score": 80,
                        "odi": 2.0, "readiness_score": 70, "resting_hr": 65}
    coordinator.host = "example.invalid"
    coordinator.apptoken = "synthetic-token"
    coordinator.userid = "test"
    band = [{"date_time": "2026-01-02", "summary": "new"},
            {"date_time": "2026-01-01", "summary": "old"}]
    async def events(*args, **kwargs):
        return {
            "blood_oxygen": [{"timestamp": 2, "spo2": 98},
                             {"timestamp": 1, "subType": "odi", "score": 90, "odi": 0}],
            "readiness": [{"timestamp": 2, "subType": "watch_score",
                           "rdnsScore": 85, "ahiScore": 95}],
        }.get(args[4], [])
    with patch.object(module, "async_get_clientsession"), \
         patch.object(module, "async_fetch_band_data", AsyncMock(return_value=band)), \
         patch.object(module, "decode_band_summary", side_effect=lambda raw: {
             "slp": {"ss": 88 if raw == "new" else 60, "dp": 60, "lt": 240, "dt": 60}}), \
         patch.object(module, "async_fetch_user_events", side_effect=events), \
         patch.object(module, "async_fetch_v2_events", AsyncMock(return_value=[])), \
         patch.object(module, "async_fetch_sport_load", AsyncMock(return_value=[])), \
         patch.object(module, "async_fetch_weight_records", AsyncMock(return_value=[])), \
         patch("custom_components.zepp.api.async_fetch_devices", AsyncMock(return_value=[])), \
         patch("homeassistant.components.recorder.get_instance") as recorder:
        recorder.return_value.async_add_executor_job = AsyncMock()
        result = await module.ZeppCoordinator._fetch_metrics(coordinator)
    assert result["sleep_score"] == 88
    assert result["sleep_duration"] == 360
    assert result["spo2"] == 98
    assert result["odi"] == 0
    assert result["breathing_score"] == 95
    assert result["readiness_score"] == 85
