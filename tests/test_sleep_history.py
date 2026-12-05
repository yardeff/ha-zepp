"""Regression tests for additional sleep history."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.zepp import history_sync as module


@pytest.mark.parametrize(("sleep", "expected"), [
    ({"dp": 60, "lt": 240, "dt": 60, "wk": 15, "wc": 2},
     {"light_sleep": 240, "rem_sleep": 60, "awake_time": 15,
      "wake_count": 2, "sleep_duration": 360}),
    ({"dp": 60, "lt": 240, "wk": 0, "wc": 0},
     {"light_sleep": 240, "awake_time": 0, "wake_count": 0}),
    ({"dp": -1, "lt": float("nan"), "dt": float("inf"),
      "wk": None, "wc": True}, {}),
    ({}, {}),
    (None, {}),
])
def test_extra_sleep_values(sleep, expected):
    assert module._extra_sleep_values(sleep) == expected


@pytest.mark.asyncio
async def test_history_import_adds_only_completed_sleep_days(monkeypatch):
    now = datetime.now(timezone.utc)
    yesterday = (now - timedelta(days=1)).date().isoformat()
    today = now.date().isoformat()
    summary = {"slp": {"dp": 60, "lt": 240, "dt": 60, "wk": 15, "wc": 2}}
    hass = SimpleNamespace(data={}, config=SimpleNamespace(time_zone="UTC"))
    monkeypatch.setattr(module, "async_get_clientsession", Mock())
    monkeypatch.setattr(module, "async_fetch_band_data", AsyncMock(return_value=[
        {"date_time": yesterday, "summary": "past"},
        {"date_time": today, "summary": "today"},
    ]))
    monkeypatch.setattr(module, "decode_band_summary", Mock(return_value=summary))
    monkeypatch.setattr(module, "async_fetch_user_events", AsyncMock(return_value=[]))
    monkeypatch.setattr(module, "async_dispatcher_send", Mock())
    from homeassistant.helpers import entity_registry
    registry = Mock()
    registry.async_get_entity_id.side_effect = lambda platform, domain, uid: "sensor." + uid
    monkeypatch.setattr(entity_registry, "async_get", Mock(return_value=registry))
    importer = Mock()
    monkeypatch.setattr(module, "async_import_statistics", importer)
    await module.async_sync_historical_data(hass, {
        module.CONF_APPTOKEN: "synthetic",
        module.CONF_USERID: "test",
        module.CONF_REGION_HOST: "example.invalid",
        "devices": [{"device_id": "test", "device_name": "Test"}],
    }, days=2)
    imports = {call.args[1]["statistic_id"]: (call.args[1], call.args[2])
               for call in importer.call_args_list}
    for suffix, value in module._extra_sleep_values(summary["slp"]).items():
        metadata, rows = imports["sensor.test_" + suffix]
        assert metadata["unit_of_measurement"] == (None if suffix == "wake_count" else "min")
        assert metadata["unit_class"] == ("unitless" if suffix == "wake_count" else "duration")
        assert metadata["has_sum"] is False
        assert len(rows) == 1
        assert rows[0]["start"].date().isoformat() == yesterday
        assert rows[0]["mean"] == value
