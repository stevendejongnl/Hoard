import logging
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest

from app.influx import InfluxClient
from tests.settings_fakes import isolated_settings


class RecordingQueryApi:
    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure
        self.flux = ""

    def query(self, flux: str, org: str | None = None) -> list:
        self.flux = flux
        if self.failure:
            raise self.failure
        return []


class FakeConnection:
    def __init__(self, query_api: RecordingQueryApi) -> None:
        self._query_api = query_api

    def query_api(self) -> RecordingQueryApi:
        return self._query_api

    def write_api(self, write_options: Any = None) -> None:
        return None


def build_client(failure: Exception | None = None) -> tuple[InfluxClient, RecordingQueryApi]:
    query_api = RecordingQueryApi(failure)
    return InfluxClient(isolated_settings(), connection=FakeConnection(query_api)), query_api


async def test_the_average_price_window_is_sent_in_utc() -> None:
    client, query_api = build_client()
    amsterdam = timezone(timedelta(hours=2))
    await client.query_avg_price_between(
        datetime(2026, 7, 1, 14, 0, tzinfo=amsterdam), datetime(2026, 7, 1, 15, 0, tzinfo=amsterdam)
    )
    assert "range(start: 2026-07-01T12:00:00Z, stop: 2026-07-01T13:00:00Z)" in query_api.flux


async def test_the_end_time_window_is_sent_in_utc() -> None:
    client, query_api = build_client()
    await client.query_by_end_time("benchy.gcode", datetime(2026, 7, 1, 12, 0, tzinfo=UTC).timestamp())
    assert "range(start: 2026-07-01T11:55:00Z, stop: 2026-07-01T12:05:00Z)" in query_api.flux


@pytest.mark.parametrize(
    "call",
    [
        lambda client: client.query_history_between(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)),
        lambda client: client.query_history(),
        lambda client: client.query_by_end_time("benchy.gcode", 1000.0),
        lambda client: client.count_history(),
        lambda client: client.query_avg_price_between(
            datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)
        ),
        lambda client: client.oldest_electricity_price(),
    ],
)
async def test_a_failing_query_is_logged_as_a_warning(call: Any, caplog: pytest.LogCaptureFixture) -> None:
    client, _query_api = build_client(ConnectionError("influx is down"))
    with caplog.at_level(logging.WARNING, logger="app.influx"):
        await call(client)
    assert "influx is down" in caplog.text
