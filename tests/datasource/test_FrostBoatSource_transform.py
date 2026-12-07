# SPDX-FileCopyrightText: 2025 Louis Pauchet <louis.pauchet@insa-rouen.fr>
# SPDX-License-Identifier:  EUPL-1.2

"""
Exact-value tests for FrostBoatSource (moving stations on the Frost API).

The ConfigHandler is mocked and requests.Session.get is patched: no network,
no config files.
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from source.datasource.FrostBoatSource import FrostBoatSource  # noqa: E402

STATION = "SN77051"
VARIABLES = {
    "airTemperature": "air_temperature",
    "windSpeed": "wind_speed",
    "seaSurfaceTemperature": None,  # not measured on this boat
}


@pytest.fixture
def boat():
    source = FrostBoatSource("key")
    source.config = MagicMock()
    source.config.get_variable.side_effect = lambda _id: dict(VARIABLES)
    return source


def _response(payload):
    resp = MagicMock()
    resp.json.return_value = payload
    resp.raise_for_status.return_value = None
    return resp


def _record(when, temp, wind, lat=78.2, lon=15.6, extra=()):
    observations = [
        {"elementId": "latitude", "value": lat},
        {"elementId": "longitude", "value": lon},
        {"elementId": "air_temperature", "value": temp},
        {"elementId": "wind_speed", "value": wind},
        *extra,
    ]
    return {
        "sourceId": f"{STATION}:0",
        "referenceTime": when,
        "observations": observations,
    }


def test_api_key_from_environment(monkeypatch):
    monkeypatch.setenv("SWI_FROST_API_KEY", "env-key")
    source = FrostBoatSource("ignored")
    assert source.session.auth == ("env-key", "")


@patch("requests.Session.get")
def test_fetch_station_data_error_returns_none(mock_get, boat):
    mock_get.side_effect = requests.exceptions.ConnectionError("down")
    assert boat.fetch_station_data(STATION) is None


@patch("requests.Session.get")
def test_fetch_realtime_requests_position_and_mapped_elements(mock_get, boat):
    mock_get.return_value = _response(
        {"data": [_record("2025-01-01T12:00:00.000Z", -3.0, 4.0)]}
    )

    data = boat.fetch_realtime_data(STATION)

    params = mock_get.call_args.kwargs["params"]
    assert (
        params
        == {
            "sources": STATION,
            "elements": "latitude,longitude,air_temperature,wind_speed",  # None mapping skipped
            "referencetime": "latest",
        }
    )
    assert data == {
        "id": STATION,
        "timeseries": [
            {
                "timestamp": "2025-01-01T12:00:00.000Z",
                "airTemperature": -3.0,
                "windSpeed": 4.0,
                "location": {"lat": 78.2, "lon": 15.6},
            }
        ],
    }


@patch("requests.Session.get")
def test_fetch_realtime_request_error_returns_none(mock_get, boat):
    mock_get.side_effect = requests.exceptions.HTTPError("412 no data")
    assert boat.fetch_realtime_data(STATION) is None


def test_transform_realtime_without_position_has_no_location(boat):
    record = _record("2025-01-01T12:00:00Z", 1.0, 2.0)
    record["observations"] = record["observations"][2:]  # drop lat/lon
    data = boat.transform_realtime_data({"data": [record]}, STATION)
    assert "location" not in data["timeseries"][0]
    assert data["timeseries"][0]["airTemperature"] == 1.0


def test_transform_realtime_ignores_unmapped_elements(boat):
    record = _record(
        "2025-01-01T12:00:00Z",
        1.0,
        2.0,
        extra=[{"elementId": "sea_water_salinity", "value": 34}],
    )
    obs = boat.transform_realtime_data({"data": [record]}, STATION)["timeseries"][0]
    assert set(obs) == {"timestamp", "airTemperature", "windSpeed", "location"}


@pytest.mark.parametrize("sources", [[], [1, 2]], ids=["no-source", "two-sources"])
def test_transform_realtime_needs_exactly_one_source(boat, sources):
    data = [_record("2025-01-01T12:00:00Z", 1.0, 2.0) for _ in sources]
    assert boat.transform_realtime_data({"data": data}, STATION) is None


def test_transform_realtime_bad_timestamp_returns_none(boat):
    record = _record("yesterday", 1.0, 2.0)
    assert boat.transform_realtime_data({"data": [record]}, STATION) is None


@patch("requests.Session.get")
def test_fetch_timeseries_resamples_to_first_value_per_hour(mock_get, boat):
    payload = {
        "data": [
            _record("2025-01-01T10:00:00Z", -2.0, 4.0),
            _record("2025-01-01T10:05:00Z", -4.0, 6.0),  # same 10-min bin: averaged
            _record("2025-01-01T10:20:00Z", 9.0, 9.0),  # later bin in the hour: ignored
            _record("2025-01-01T11:10:00Z", 1.0, 1.0, lat=78.3, lon=15.7),
        ]
    }
    mock_get.return_value = _response(payload)

    data = boat.fetch_timeseries_data(
        STATION, "2025-01-01T10:00:00Z", "2025-01-01T12:00:00Z"
    )

    assert mock_get.call_args.kwargs["params"]["referencetime"] == (
        "2025-01-01T10:00:00Z/2025-01-01T12:00:00Z"
    )
    assert data["id"] == STATION
    first, second = data["timeseries"]
    assert first["timestamp"] == "2025-01-01T10:00:00.000Z"
    assert (first["airTemperature"], first["windSpeed"]) == (-3.0, 5.0)
    assert first["location"] == {"lat": 78.2, "lon": 15.6}
    assert second["timestamp"] == "2025-01-01T11:00:00.000Z"
    assert second["location"] == {"lat": 78.3, "lon": 15.7}


@patch("requests.Session.get")
def test_fetch_timeseries_request_error_returns_none(mock_get, boat):
    mock_get.side_effect = requests.exceptions.Timeout("slow")
    assert boat.fetch_timeseries_data(STATION, "a", "b") is None


def test_transform_timeseries_auto_returns_raw_frame(boat):
    payload = {
        "data": [
            _record("2025-01-01T10:00:00Z", 1.0, 2.0),
            _record("2025-01-01T10:01:00Z", 3.0, 4.0),
        ]
    }
    df = boat.transform_timeseries_data(
        payload, STATION, return_df=True, resample="AUTO"
    )
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert list(df["airTemperature"]) == [1.0, 3.0]


def test_transform_timeseries_empty_payload(boat):
    assert boat.transform_timeseries_data({}, STATION) == {
        "id": STATION,
        "timeseries": [],
    }
    assert boat.transform_timeseries_data({"data": []}, STATION, return_df=True).empty


def test_transform_timeseries_error_returns_none(boat):
    boat.config.get_variable.side_effect = KeyError(STATION)
    assert boat.transform_timeseries_data({"data": []}, STATION) is None


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


@pytest.mark.parametrize(
    "realtime",
    [
        None,
        {"timeseries": []},
        {"timeseries": [{"airTemperature": 1}]},
        {"timeseries": [{"timestamp": "bad"}]},
    ],
    ids=["no-data", "empty", "no-timestamp", "bad-timestamp"],
)
def test_is_station_online_offline_cases(boat, realtime):
    with patch.object(boat, "fetch_realtime_data", return_value=realtime):
        assert boat.is_station_online(STATION) is False


def test_is_station_online_by_age(boat):
    now = datetime.now(timezone.utc)
    with patch.object(
        boat,
        "fetch_realtime_data",
        return_value={"timeseries": [{"timestamp": _iso(now - timedelta(minutes=30))}]},
    ):
        assert boat.is_station_online(STATION) is True
        assert boat.is_station_online(STATION, max_inactive_minutes=10) is False
