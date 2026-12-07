# SPDX-FileCopyrightText: 2025 Louis Pauchet <louis.pauchet@insa-rouen.fr>
# SPDX-License-Identifier:  EUPL-1.2

"""
CacheHandler: defaults, skip/error paths of the caching jobs, and the file helpers.

get_datasource is patched where CacheHandler uses it and the ConfigHandler is a
mock, so everything happens in tmp_path.
"""

import json
import os
import sys
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from source.cacheHandler.cacheHandler import CacheHandler  # noqa: E402
from source.configHandler.confighandler import ConfigHandler  # noqa: E402

PATHS = {
    "station_status": "status/",
    "realtime_data": "latest/",
    "historical": "historical/",
    "hourly_data": "hourly/",
    "online": "online/",
    "offline": "offline/",
}


@pytest.fixture
def handler(tmp_path):
    ch = CacheHandler(directory=str(tmp_path), path_config=dict(PATHS))
    ch.config = MagicMock(spec=ConfigHandler)
    ch.config.get_stations.return_value = []
    return ch


def _read(tmp_path, rel):
    with open(tmp_path / rel, encoding="utf-8") as f:
        return json.load(f)


def test_defaults(tmp_path):
    ch = CacheHandler(directory=str(tmp_path / "new"))
    assert os.path.isdir(tmp_path / "new")  # created on init
    assert ch.path_config["realtime_data"] == "./realtime/000_latest_obs/"
    assert ch.path_config["historical"] == "./historical/000_long_timeseries/"
    assert ch.cleaning_list == ["online", "offline"]
    assert ch.online_stations == []


def test_custom_cleaning_list(tmp_path):
    assert CacheHandler(
        directory=str(tmp_path), cleaning_list=["online"]
    ).cleaning_list == ["online"]


# --- cache_realtime_data ----------------------------------------------------------


def test_realtime_refreshes_status_then_stops_when_nothing_online(handler, tmp_path):
    with patch.object(handler, "cache_stations_status") as status:
        handler.cache_realtime_data()
    status.assert_called_once()
    assert not (tmp_path / "latest").exists()  # nothing written


@patch("source.cacheHandler.cacheHandler.get_datasource")
def test_realtime_skips_empty_and_failing_stations(get_ds, handler, tmp_path):
    handler.online_stations = ["ok", "empty", "broken"]
    good, empty = MagicMock(), MagicMock()
    good.fetch_realtime_data.return_value = {"id": "ok", "timeseries": [{"t": 1}]}
    empty.fetch_realtime_data.return_value = None

    def factory(station, config):
        if station == "broken":
            raise RuntimeError("no datasource")
        return {"ok": good, "empty": empty}[station]

    get_ds.side_effect = factory
    handler.cache_realtime_data()

    assert _read(tmp_path, "latest/latest_dict.json") == {
        "ok": {"id": "ok", "timeseries": [{"t": 1}]}
    }


# --- cache_past_hourly_data -------------------------------------------------------


def test_hourly_refreshes_status_then_stops_when_nothing_online(handler, tmp_path):
    with patch.object(handler, "cache_stations_status") as status:
        handler.cache_past_hourly_data()
    status.assert_called_once()
    assert not (tmp_path / "hourly").exists()


@patch("source.cacheHandler.cacheHandler.get_datasource")
def test_hourly_skips_none_and_failing_stations(get_ds, handler, tmp_path):
    handler.online_stations = ["none", "broken"]
    none_ds = MagicMock()
    none_ds.fetch_timeseries_data.return_value = None

    def factory(station, config):
        if station == "broken":
            raise RuntimeError("boom")
        return none_ds

    get_ds.side_effect = factory
    handler.cache_past_hourly_data(hours_ago=2)

    # Every hourly file is still written, empty: the API keeps serving a valid shape
    assert _read(tmp_path, "hourly/-1.json") == {}
    assert _read(tmp_path, "hourly/-2.json") == {}
    assert not (tmp_path / "historical").exists()


@patch("source.cacheHandler.cacheHandler.get_datasource")
def test_hourly_writes_parquet_and_hour_slots(get_ds, handler, tmp_path):
    from source.datasource.datasource import DataSource

    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    index = pd.DatetimeIndex([now - pd.Timedelta(hours=1), now - pd.Timedelta(hours=2)])
    frame = pd.DataFrame({"airTemperature": [-1.0, -2.0]}, index=index)
    ds = MagicMock()
    ds.fetch_timeseries_data.return_value = frame
    ds.df_to_timeserie.side_effect = lambda df: DataSource.df_to_timeserie(ds, df)
    get_ds.return_value = ds
    handler.online_stations = ["st"]

    handler.cache_past_hourly_data(hours_ago=3)

    assert (
        _read(tmp_path, "hourly/-1.json")["st"]["timeseries"][0]["airTemperature"]
        == -1.0
    )
    assert (
        _read(tmp_path, "hourly/-2.json")["st"]["timeseries"][0]["airTemperature"]
        == -2.0
    )
    # no record for that hour: the slot says so instead of disappearing
    assert _read(tmp_path, "hourly/-3.json")["st"] == {"id": "st", "timeseries": None}
    parquet = tmp_path / "historical" / "st" / f"{now.strftime('%Y-%m-%d')}.parquet"
    assert parquet.exists()
    assert not parquet.with_name(parquet.name + ".tmp").exists()


# --- file helpers -----------------------------------------------------------------


def test_clear_cache_deletes_configured_entries_only(handler, tmp_path):
    (tmp_path / "online").mkdir()
    (tmp_path / "online" / "x.json").write_text("{}")
    (tmp_path / "offline").mkdir()
    handler._clear_cache(["online", "not-configured"])
    assert not (tmp_path / "online").exists()
    assert (tmp_path / "offline").exists()


def test_write_cache_unserializable_leaves_no_file(handler, tmp_path):
    handler._write_cache({"bad": object()}, "status/out.json")
    assert not (tmp_path / "status" / "out.json").exists()
    handler._write_cache({"good": 1}, "status/out.json")
    assert _read(tmp_path, "status/out.json") == {"good": 1}


def test_read_cache_paths(handler, tmp_path):
    (tmp_path / "ok.json").write_text('{"a": 1}', encoding="utf-8")
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "a_dir").mkdir()
    assert handler._read_cache("ok.json") == {"a": 1}
    assert handler._read_cache("missing.json") is None
    assert handler._read_cache("bad.json") is None
    assert handler._read_cache("a_dir") is None  # IsADirectoryError: generic branch


def test_delete_path_file_dir_missing_and_error(handler, tmp_path):
    f = tmp_path / "f.json"
    f.write_text("{}")
    d = tmp_path / "d"
    d.mkdir()
    handler._delete_path(str(f))
    handler._delete_path(str(d))
    handler._delete_path(str(tmp_path / "missing"))  # only a warning
    assert not f.exists() and not d.exists()

    f.write_text("{}")
    with patch(
        "source.cacheHandler.cacheHandler.os.remove", side_effect=PermissionError("ro")
    ):
        handler._delete_path(str(f))  # logged, not raised
    assert f.exists()
