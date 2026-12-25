"""The heartbeat: sent once after a run that reached a station, never fatal."""

from unittest.mock import MagicMock

import pytest
import requests

import main
from source import monitoring

URL = "https://monitor.example/ping/metobs"


@pytest.fixture
def get(monkeypatch):
    mock = MagicMock(return_value=MagicMock(status_code=200))
    monkeypatch.setattr(monitoring.requests, "get", mock)
    return mock


def test_the_endpoint_is_called_once_with_a_timeout(monkeypatch, get):
    monkeypatch.setenv("SWI_METOBS_MONITORING_ENDPOINT", URL)
    assert monitoring.ping_monitoring() == 200
    get.assert_called_once_with(URL, timeout=monitoring.TIMEOUT_SECONDS)


@pytest.mark.parametrize("value", [None, ""])
def test_no_endpoint_no_call(monkeypatch, get, value):
    if value is None:
        monkeypatch.delenv("SWI_METOBS_MONITORING_ENDPOINT", raising=False)
    else:
        monkeypatch.setenv("SWI_METOBS_MONITORING_ENDPOINT", value)
    assert monitoring.ping_monitoring() is None
    get.assert_not_called()


def test_a_failed_ping_is_not_fatal(monkeypatch, get):
    monkeypatch.setenv("SWI_METOBS_MONITORING_ENDPOINT", URL)
    get.side_effect = requests.ConnectionError("down")
    assert monitoring.ping_monitoring() is None


class FakeHandler:
    def __init__(self, online=("SN99870",), fail=False):
        self.online_stations = list(online)
        self.fail = fail
        self.calls = []

    def cache_stations_status(self):
        self.calls.append("status")

    def cache_realtime_data(self):
        self.calls.append("realtime")

    def cache_past_hourly_data(self):
        self.calls.append("hourly")
        if self.fail:
            raise RuntimeError("hourly failed")


@pytest.fixture
def run(monkeypatch):
    pings = []
    monkeypatch.setattr(main, "ping_monitoring", lambda: pings.append(True))

    def run(handler):
        monkeypatch.setattr(main, "CacheHandler", lambda: handler)
        main.main()
        return pings

    return run


def test_a_successful_run_sends_one_heartbeat_at_the_end(run):
    handler = FakeHandler()
    assert run(handler) == [True]
    assert handler.calls == ["status", "realtime", "hourly"]


def test_a_run_that_reached_no_station_sends_none(run):
    assert run(FakeHandler(online=())) == []


def test_a_failed_run_sends_none(monkeypatch):
    pings = []
    monkeypatch.setattr(main, "ping_monitoring", lambda: pings.append(True))
    monkeypatch.setattr(main, "CacheHandler", lambda: FakeHandler(fail=True))
    with pytest.raises(RuntimeError):
        main.main()
    assert pings == []
