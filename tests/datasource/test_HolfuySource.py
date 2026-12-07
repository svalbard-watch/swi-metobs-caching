import os
import sys
from unittest.mock import MagicMock, patch

import pytest
import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from source.datasource.HolfuySource import HolfuySource


# Mapping as in the station config: "group_field" reads a nested value.
VARIABLES = {
    "airTemperature": "temperature",
    "windSpeed": "wind_speed",
    "windSpeedGust": "wind_gust",
    "windDirection": "wind_direction",
    "relativeHumidity": "humidity",
}

LIVE = {
    "stationId": 101,
    "stationName": "Test",
    "dateTime": "2025-01-01 12:00:00",
    "wind": {"speed": 3.2, "gust": 5.1, "min": 1.0, "direction": 180, "unit": "m/s"},
    "temperature": -5.2,
}


def _measurement(when, speed, temperature):
    return {
        "dateTime": when,
        "wind": {"speed": speed, "gust": speed + 2, "direction": 90},
        "temperature": temperature,
        "humidity": 80,
    }


ARCHIVE = {
    "measurements": [
        _measurement("2025-01-01 09:50:00", 9.0, -9.0),  # before the window
        _measurement("2025-01-01 10:00:00", 2.0, -6.0),
        _measurement("2025-01-01 10:30:00", 4.0, -4.0),
        _measurement("2025-01-01 11:10:00", 6.0, -2.0),
        _measurement("2025-01-01 12:30:00", 9.0, 9.0),  # after the window
    ]
}


@pytest.fixture
def holfuy_source():
    source = HolfuySource("testpw")
    source.logger = MagicMock()
    source.config = MagicMock()
    source.config.get_variable.side_effect = lambda _id: dict(VARIABLES)
    return source


def _response(payload):
    resp = MagicMock()
    resp.json.return_value = payload
    resp.raise_for_status.return_value = None
    return resp


@patch("requests.Session.post")
def test_fetch_realtime_sends_key_in_post_body(mock_post, holfuy_source):
    resp = MagicMock()
    resp.json.return_value = {}
    resp.raise_for_status.return_value = None
    mock_post.return_value = resp
    holfuy_source.transform_realtime_data = MagicMock(return_value={"ok": True})

    holfuy_source.fetch_realtime_data("101")

    args, kwargs = mock_post.call_args
    assert "pw=" not in args[0]  # key must not be in the URL
    assert kwargs["data"] == {"pw": "testpw"}  # key travels in the POST body


@patch("requests.Session.post")
def test_is_station_online_sends_key_in_post_body(mock_post, holfuy_source):
    resp = MagicMock()
    resp.json.return_value = {}  # no error keys => considered online
    resp.raise_for_status.return_value = None
    mock_post.return_value = resp

    assert holfuy_source.is_station_online("101") is True
    args, kwargs = mock_post.call_args
    assert "pw=" not in args[0]
    assert kwargs["data"] == {"pw": "testpw"}


@patch("requests.Session.post")
def test_is_station_online_handles_request_error(mock_post, holfuy_source):
    mock_post.side_effect = requests.exceptions.ConnectionError("boom")
    # must not raise; returns False and routes through _handle_error
    assert holfuy_source.is_station_online("101") is False


def test_handle_error_redacts_secret_in_url(holfuy_source):
    err = requests.exceptions.HTTPError(
        "500 Server Error for url: https://api.holfuy.com/live/?s=101&pw=SECRET123&utc"
    )
    holfuy_source._handle_error(err)
    logged = holfuy_source.logger.error.call_args[0][0]
    assert "SECRET123" not in logged
    assert "pw=<redacted>" in logged


def test_api_key_falls_back_to_environment(monkeypatch):
    monkeypatch.setenv("SWI_HOLFUY_API_KEY", "from-env")
    assert HolfuySource("ignored").api_key == "from-env"


def test_fetch_station_data_is_empty(holfuy_source):
    assert holfuy_source.fetch_station_data("101") == {}


@patch("requests.Session.post")
def test_fetch_realtime_maps_flat_and_nested_values(mock_post, holfuy_source):
    mock_post.return_value = _response(LIVE)

    data = holfuy_source.fetch_realtime_data("101")

    assert "s=101" in mock_post.call_args.args[0]
    assert data == {
        "id": "101",
        "timeseries": [
            {
                "timestamp": "2025-01-01T12:00:00.000Z",
                "airTemperature": -5.2,
                "windSpeed": 3.2,
                "windSpeedGust": 5.1,
                "windDirection": 180,
                "relativeHumidity": None,  # not reported by this station
            }
        ],
    }


@patch("requests.Session.post")
def test_fetch_realtime_request_error_returns_none(mock_post, holfuy_source):
    mock_post.side_effect = requests.exceptions.Timeout("slow")
    assert holfuy_source.fetch_realtime_data("101") is None


def test_transform_realtime_without_timestamp_returns_none(holfuy_source):
    assert (
        holfuy_source.transform_realtime_data({**LIVE, "dateTime": ""}, "101") is None
    )


def test_transform_realtime_error_response_returns_none(holfuy_source):
    # An error payload has no dateTime at all
    assert holfuy_source.transform_realtime_data({"error": "bad pw"}, "101") is None


@patch("requests.Session.post")
def test_fetch_timeseries_widens_query_and_filters_window(mock_post, holfuy_source):
    mock_post.return_value = _response(ARCHIVE)

    data = holfuy_source.fetch_timeseries_data(
        "101", "2025-01-01T10:00:00", "2025-01-01T12:00:00"
    )

    url = mock_post.call_args.args[0]
    # one day of margin on each side; the exact window is applied afterwards
    assert "start_date=2024-12-31" in url and "stop_date=2025-01-02" in url
    assert "pw=" not in url and mock_post.call_args.kwargs["data"] == {"pw": "testpw"}
    stamps = [row["timestamp"] for row in data["timeseries"]]
    assert stamps == ["2025-01-01T10:00:00.000Z", "2025-01-01T11:00:00.000Z"]
    first = data["timeseries"][0]
    assert first["windSpeed"] == 3.0  # mean of 10:00 and 10:30
    assert first["airTemperature"] == -5.0
    assert first["windSpeedGust"] == 5.0


@patch("requests.Session.post")
def test_fetch_timeseries_request_error_returns_none(mock_post, holfuy_source):
    mock_post.side_effect = requests.exceptions.HTTPError("502")
    assert (
        holfuy_source.fetch_timeseries_data("101", "2025-01-01", "2025-01-02") is None
    )


def test_transform_timeseries_return_df_auto_keeps_raw_rows(holfuy_source):
    df = holfuy_source.transform_timeseries_data(
        ARCHIVE, "101", return_df=True, resample="AUTO"
    )
    assert len(df) == 5
    assert str(df.index.tz) == "UTC"
    assert list(df["relativeHumidity"]) == [80.0] * 5


def test_transform_timeseries_unreported_variable_is_nan(holfuy_source):
    no_humidity = {
        "measurements": [
            {k: v for k, v in m.items() if k != "humidity"}
            for m in ARCHIVE["measurements"]
        ]
    }
    df = holfuy_source.transform_timeseries_data(
        no_humidity, "101", return_df=True, resample="AUTO"
    )
    assert df["relativeHumidity"].isna().all()
    assert df["windSpeed"].notna().all()


def test_resampled_series_keeps_hours_with_one_missing_variable(holfuy_source):
    no_humidity = {
        "measurements": [
            {k: v for k, v in m.items() if k != "humidity"}
            for m in ARCHIVE["measurements"]
        ]
    }
    data = holfuy_source.transform_timeseries_data(no_humidity, "101")
    assert len(data["timeseries"]) == 4


def test_zero_readings_are_kept(holfuy_source):
    calm = {
        **LIVE,
        "temperature": 0.0,
        "wind": {"speed": 0.0, "gust": 0.0, "direction": 0},
    }
    ts = holfuy_source.transform_realtime_data(calm, "101")["timeseries"][0]
    assert (ts["airTemperature"], ts["windSpeed"], ts["windDirection"]) == (0.0, 0.0, 0)


def test_zero_readings_are_kept_in_the_archive(holfuy_source):
    archive = {"measurements": [_measurement("2025-01-01 10:00:00", 0.0, 0.0)]}
    df = holfuy_source.transform_timeseries_data(
        archive, "101", return_df=True, resample="AUTO"
    )
    assert (df["airTemperature"].iloc[0], df["windSpeed"].iloc[0]) == (0.0, 0.0)


def test_missing_timestamp_is_an_error(holfuy_source):
    assert (
        holfuy_source.transform_realtime_data({**LIVE, "dateTime": ""}, "101") is None
    )


@pytest.mark.parametrize(
    "start, end, expected",
    [
        ("2025-01-01T10:30:00", None, 3),
        (None, "2025-01-01T10:00:00", 2),
    ],
    ids=["start-only", "end-only"],
)
def test_transform_timeseries_one_sided_window(holfuy_source, start, end, expected):
    df = holfuy_source.transform_timeseries_data(
        ARCHIVE, "101", return_df=True, resample="AUTO", start_time=start, end_time=end
    )
    assert len(df) == expected


def test_transform_timeseries_no_measurements(holfuy_source):
    assert holfuy_source.transform_timeseries_data({}, "101") == {
        "id": "101",
        "timeseries": [],
    }
    assert holfuy_source.transform_timeseries_data(
        {"measurements": []}, "101", return_df=True, start_time="2025-01-01"
    ).empty


def test_transform_timeseries_without_timestamp_returns_none(holfuy_source):
    broken = {"measurements": [{**_measurement("x", 1.0, 1.0), "dateTime": None}]}
    assert holfuy_source.transform_timeseries_data(broken, "101") is None


@patch("requests.Session.post")
def test_is_station_online_error_payload_is_offline(mock_post, holfuy_source):
    for payload in ({"error": "Station offline"}, {"errorCode": 3}):
        mock_post.return_value = _response(payload)
        assert holfuy_source.is_station_online("101") is False
