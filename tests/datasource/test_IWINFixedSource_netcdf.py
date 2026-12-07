# SPDX-FileCopyrightText: 2025 Louis Pauchet <louis.pauchet@insa-rouen.fr>
# SPDX-License-Identifier:  EUPL-1.2

"""
IWINFixedSource against real (small) NetCDF files written to tmp_path.

The station URL pattern points at tmp_path with the same strftime placeholders
as the THREDDS URLs, so _load_file, the day fallback and netCDF4 parsing all
run for real, without network.
"""

import os
import sys
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import netCDF4 as nc
import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from source.datasource.IWINFixedSource import IWINFixedSource  # noqa: E402

STATION = "IWIN_TEST"
VARIABLES = {
    "airTemperature": "air_temperature",
    "windSpeed": "wind_speed",
    "seaTemp": None,
}


def _write(
    path, times, temps, winds, units="seconds since 1970-01-01 00:00:00", title="t"
):
    with nc.Dataset(path, "w") as ds:
        ds.title = title
        ds.createDimension("time", len(times))
        t = ds.createVariable("time", "f8", ("time",))
        if units:
            t.units = units
        t[:] = nc.date2num(times, "seconds since 1970-01-01 00:00:00")
        ds.createVariable("air_temperature", "f4", ("time",))[:] = temps
        if winds is not None:
            ds.createDimension("short", len(winds))
            ds.createVariable("wind_speed", "f4", ("short",))[:] = winds


@pytest.fixture
def iwin(tmp_path):
    source = IWINFixedSource()
    source.config = MagicMock()
    source.config.get_metadata.return_value = {"url": str(tmp_path / "iwin_%Y%m%d.nc")}
    source.config.get_variable.side_effect = lambda _id: dict(VARIABLES)
    return source


def _today_file(tmp_path, old=0):
    return str(
        tmp_path / (date.today() - timedelta(days=old)).strftime("iwin_%Y%m%d.nc")
    )


def test_realtime_reads_last_record_of_today(iwin, tmp_path):
    times = [datetime(2025, 1, 1, 12, 0), datetime(2025, 1, 1, 12, 10)]
    _write(_today_file(tmp_path), times, [-4.0, -3.5], [5.0, 6.0])

    data = iwin.fetch_realtime_data(STATION)

    assert data == {
        "id": STATION,
        "timeseries": [
            {
                "timestamp": "2025-01-01T12:10:00",
                "airTemperature": -3.5,
                "windSpeed": 6.0,
            }
        ],
    }


def test_realtime_skips_a_variable_that_cannot_be_read(iwin, tmp_path):
    # wind_speed has only one value: index 1 is out of range -> warning, value omitted
    times = [datetime(2025, 1, 1, 12, 0), datetime(2025, 1, 1, 12, 10)]
    _write(_today_file(tmp_path), times, [-4.0, -3.5], [5.0])
    obs = iwin.fetch_realtime_data(STATION)["timeseries"][0]
    assert obs == {"timestamp": "2025-01-01T12:10:00", "airTemperature": -3.5}


def test_realtime_without_today_file_raises(iwin):
    with pytest.raises(FileNotFoundError):
        iwin.fetch_realtime_data(STATION)


def test_realtime_without_mapping_raises(iwin, tmp_path):
    _write(_today_file(tmp_path), [datetime(2025, 1, 1)], [1.0], None)
    iwin.config.get_variable.side_effect = lambda _id: {}
    with pytest.raises(ValueError, match="No variable mappings"):
        iwin.fetch_realtime_data(STATION)


def test_realtime_without_time_variable_raises_value_error(iwin, tmp_path):
    with nc.Dataset(_today_file(tmp_path), "w") as ds:
        ds.createDimension("x", 1)
        ds.createVariable("air_temperature", "f4", ("x",))[:] = [1.0]
    with pytest.raises(ValueError, match="Time variable not found"):
        iwin.fetch_realtime_data(STATION)


def test_realtime_time_without_units_is_reraised(iwin, tmp_path):
    _write(_today_file(tmp_path), [datetime(2025, 1, 1)], [1.0], None, units=None)
    with pytest.raises(AttributeError):
        iwin.fetch_realtime_data(STATION)


def test_transform_realtime_keeps_only_mapped_keys(iwin):
    raw = {"airTemperature": 1.0, "seaTemp": 2.0, "other": 3.0}
    assert iwin.transform_realtime_data(raw, STATION) == {"airTemperature": 1.0}


def test_transform_realtime_without_mapping_raises(iwin):
    iwin.config.get_variable.side_effect = lambda _id: None
    with pytest.raises(ValueError):
        iwin.transform_realtime_data({}, STATION)


def test_station_data_falls_back_to_yesterday(iwin, tmp_path):
    _write(
        _today_file(tmp_path, old=1),
        [datetime(2025, 1, 1)],
        [1.0],
        None,
        title="yesterday",
    )
    assert iwin.fetch_station_data(STATION)["title"] == "yesterday"


def test_station_data_prefers_today(iwin, tmp_path):
    _write(_today_file(tmp_path), [datetime(2025, 1, 1)], [1.0], None, title="today")
    _write(
        _today_file(tmp_path, old=1),
        [datetime(2025, 1, 1)],
        [1.0],
        None,
        title="yesterday",
    )
    assert iwin.fetch_station_data(STATION)["title"] == "today"


def test_station_data_missing_both_days_raises(iwin):
    with pytest.raises(FileNotFoundError, match="today or yesterday"):
        iwin.fetch_station_data(STATION)


@pytest.mark.parametrize("metadata", [None, {}, {"name": "no url"}])
def test_load_file_needs_a_url(iwin, metadata):
    iwin.config.get_metadata.return_value = metadata
    with pytest.raises(ValueError, match="Invalid or missing metadata"):
        iwin._load_file(STATION)


def test_load_file_unreadable_file_is_reraised(iwin, tmp_path):
    with open(_today_file(tmp_path), "wb") as f:
        f.write(b"this is not netcdf")
    with pytest.raises(OSError):
        iwin._load_file(STATION)


def test_timeseries_is_not_supported(iwin):
    with pytest.raises(NotImplementedError):
        iwin.fetch_timeseries_data(STATION, "a", "b")
    with pytest.raises(NotImplementedError):
        iwin.transform_timeseries_data({}, STATION, return_df=False)


def test_fixed_iwin_stations_are_never_reported_online(iwin):
    assert iwin.is_station_online(STATION) is False


def test_numpy_scalars_become_python_numbers(iwin, tmp_path):
    _write(
        _today_file(tmp_path),
        [datetime(2025, 1, 1)],
        [np.float32(1.5)],
        [np.float32(2.5)],
    )
    obs = iwin.fetch_realtime_data(STATION)["timeseries"][0]
    assert type(obs["airTemperature"]) is float
