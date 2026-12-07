# SPDX-FileCopyrightText: 2025 Louis Pauchet <louis.pauchet@insa-rouen.fr>
# SPDX-License-Identifier:  EUPL-1.2

"""
Tests for the CSV-based IWOOSSource (GitHub-hosted IWOOS buoy dumps).

The ConfigHandler is mocked and pandas.read_csv is patched, so no config files
or network access are involved.
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from source.datasource.IWOOSSource import IWOOSSource  # noqa: E402

STATION_ID = "2025_IWOOS_id4"
VARIABLES = {"waveHeight": "pHs0", "wavePeriodLow": "pT02", "wavePeriodHigh": "pT24"}


@pytest.fixture
def iwoos_source():
    source = IWOOSSource()
    source.config = MagicMock()
    # A fresh dict per call: the source mutates the mapping it gets back.
    source.config.get_variable.side_effect = lambda _id: dict(VARIABLES)
    return source


def _frame(times, **columns):
    return pd.DataFrame(columns, index=pd.DatetimeIndex(times, name="time"))


@pytest.fixture
def raw_data():
    times = [
        datetime(2025, 1, 1, 0, 0),
        datetime(2025, 1, 1, 0, 30),
        datetime(2025, 1, 1, 1, 0),
    ]
    return _frame(
        times,
        pHs0=[1.0, 2.0, 3.0],
        pT02=[4.0, 5.0, 6.0],
        pT24=[7.0, 8.0, 9.0],
        lat=[78.1234567, 78.2, 78.3],
        lon=[15.1234567, 15.2, 15.3],
    )


def test_fetch_station_data_is_empty(iwoos_source):
    assert iwoos_source.fetch_station_data(STATION_ID) == {}


def test_open_data_joins_gps_onto_wave_stats():
    gps = _frame(
        [datetime(2025, 1, 1, 0, 0), datetime(2025, 1, 1, 1, 0)],
        lat=[78.0, 79.0],
        lon=[15.0, 16.0],
    )
    waves = _frame([datetime(2025, 1, 1, 0, 30)], pHs0=[1.5], pT02=[2.5], pT24=[3.5])
    with patch(
        "source.datasource.IWOOSSource.pd.read_csv", side_effect=[gps, waves]
    ) as read:
        result = IWOOSSource().open_data(STATION_ID)

    urls = [call.args[0] for call in read.call_args_list]
    assert urls[0].endswith(f"{STATION_ID}_data/main/gps_data_{STATION_ID}.csv")
    assert urls[1].endswith(f"{STATION_ID}_data/main/wavestat_data_{STATION_ID}.csv")
    # One row per wave record, with the position interpolated between the GPS fixes.
    assert list(result.index) == [pd.Timestamp("2025-01-01 00:30")]
    assert result.loc["2025-01-01 00:30", "lat"] == pytest.approx(78.5)
    assert result.loc["2025-01-01 00:30", "lon"] == pytest.approx(15.5)
    assert result.loc["2025-01-01 00:30", "pHs0"] == 1.5


def test_fetch_realtime_data_returns_latest_record(iwoos_source, raw_data):
    with patch.object(iwoos_source, "open_data", return_value=raw_data):
        data = iwoos_source.fetch_realtime_data(STATION_ID)

    assert data["id"] == STATION_ID
    (obs,) = data["timeseries"]
    assert obs["timestamp"] == "2025-01-01T01:00:00.000Z"
    assert obs["location"] == {"lat": 78.3, "lon": 15.3}
    assert obs["waveHeight"] == 3.0
    assert obs["wavePeriodLow"] == 6.0
    assert obs["wavePeriodHigh"] == 9.0


def test_transform_realtime_data_marks_unroundable_values_na(iwoos_source, raw_data):
    raw_data["pT24"] = raw_data["pT24"].astype(object)
    raw_data.loc[raw_data.index.max(), "pT24"] = "broken"
    data = iwoos_source.transform_realtime_data(raw_data, STATION_ID)
    assert data["timeseries"][0]["wavePeriodHigh"] == "NA"
    assert data["timeseries"][0]["waveHeight"] == 3.0


def test_transform_realtime_data_unknown_column_is_na(iwoos_source, raw_data):
    iwoos_source.config.get_variable.side_effect = lambda _id: {
        "missing": "not_a_column"
    }
    data = iwoos_source.transform_realtime_data(raw_data, STATION_ID)
    assert data["timeseries"][0]["missing"] == "NA"


def test_transform_realtime_data_empty_record_returns_none(iwoos_source):
    # A record without columns has no position: the lookup fails and the error path returns None
    empty = pd.DataFrame(index=pd.DatetimeIndex([datetime(2025, 1, 1)], name="time"))
    assert iwoos_source.transform_realtime_data(empty, STATION_ID) is None


def test_fetch_realtime_data_handles_errors(iwoos_source):
    with patch.object(iwoos_source, "open_data", side_effect=OSError("404")):
        assert iwoos_source.fetch_realtime_data(STATION_ID) is None


def test_fetch_timeseries_data_slices_and_resamples(iwoos_source, raw_data):
    with patch.object(iwoos_source, "open_data", return_value=raw_data):
        data = iwoos_source.fetch_timeseries_data(
            STATION_ID, "2025-01-01T00:00", "2025-01-01T00:59"
        )

    assert data["id"] == STATION_ID
    # 00:00 and 00:30 fall in the window and are averaged into one hourly row
    (row,) = data["timeseries"]
    assert row["timestamp"] == "2025-01-01T00:00:00.000Z"
    assert row["waveHeight"] == pytest.approx(1.5)
    assert row["location"] == {
        "lat": 78.1617,
        "lon": 15.1617,
    }  # mean, rounded to 4 decimals


def test_fetch_timeseries_data_return_df_renames_columns(iwoos_source, raw_data):
    with patch.object(iwoos_source, "open_data", return_value=raw_data):
        df = iwoos_source.fetch_timeseries_data(
            STATION_ID, "2025-01-01T00:00", "2025-01-01T01:00", return_df=True
        )
    assert isinstance(df, pd.DataFrame)
    assert {
        "waveHeight",
        "wavePeriodLow",
        "wavePeriodHigh",
        "latitude",
        "longitude",
    } <= set(df.columns)
    assert len(df) == 2  # 00:00 and 01:00 hourly bins


def test_transform_timeseries_data_auto_keeps_raw_rows(iwoos_source, raw_data):
    df = iwoos_source.transform_timeseries_data(
        raw_data, STATION_ID, return_df=True, resample="AUTO"
    )
    assert len(df) == 3
    assert list(df["waveHeight"]) == [1.0, 2.0, 3.0]


def test_transform_timeseries_data_empty_frame_is_not_resampled(iwoos_source, raw_data):
    df = iwoos_source.transform_timeseries_data(
        raw_data.iloc[0:0], STATION_ID, return_df=True
    )
    assert df.empty
    assert "waveHeight" in df.columns


def test_transform_timeseries_data_handles_errors(iwoos_source):
    iwoos_source.config.get_variable.side_effect = KeyError(STATION_ID)
    assert iwoos_source.transform_timeseries_data(pd.DataFrame(), STATION_ID) is None


def test_fetch_timeseries_data_handles_errors(iwoos_source):
    with patch.object(iwoos_source, "open_data", side_effect=OSError("down")):
        assert iwoos_source.fetch_timeseries_data(STATION_ID, "a", "b") is None


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


@pytest.mark.parametrize(
    "realtime, expected",
    [
        (None, False),
        ({"timeseries": []}, False),
        ({}, False),
        ({"timeseries": [{"waveHeight": 1}]}, False),
        ({"timeseries": [{"timestamp": "not-a-date"}]}, False),
    ],
    ids=[
        "no-data",
        "empty-timeseries",
        "missing-timeseries",
        "no-timestamp",
        "bad-timestamp",
    ],
)
def test_is_station_online_offline_cases(iwoos_source, realtime, expected):
    with patch.object(iwoos_source, "fetch_realtime_data", return_value=realtime):
        assert iwoos_source.is_station_online(STATION_ID) is expected


def test_is_station_online_recent_and_old(iwoos_source):
    now = datetime.now(timezone.utc)
    recent = {"timeseries": [{"timestamp": _iso(now - timedelta(minutes=10))}]}
    old = {"timeseries": [{"timestamp": _iso(now - timedelta(minutes=500))}]}
    with patch.object(iwoos_source, "fetch_realtime_data", return_value=recent):
        assert iwoos_source.is_station_online(STATION_ID) is True
    with patch.object(iwoos_source, "fetch_realtime_data", return_value=old):
        assert iwoos_source.is_station_online(STATION_ID) is False
        assert (
            iwoos_source.is_station_online(STATION_ID, max_inactive_minutes=600) is True
        )
