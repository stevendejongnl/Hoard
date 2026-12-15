import asyncio
import inspect
import threading
from datetime import UTC, datetime, timedelta

from app.influx import InfluxClient
from tests.influx_fakes import FakeInfluxConnection, FakeRecord, RecordingQueryApi
from tests.settings_fakes import isolated_settings

BLOCKING_METHODS_THAT_STAY_SYNCHRONOUS = {"close", "run_query"}


class ThreadRecordingQueryApi(RecordingQueryApi):
    """Waits until the event loop has run, which a query on the loop thread would never allow."""

    def __init__(self, release: threading.Event) -> None:
        super().__init__()
        self.release = release
        self.thread_id: int | None = None
        self.loop_was_free = False

    def query(self, flux: str, org: str | None = None) -> list:
        self.thread_id = threading.get_ident()
        self.loop_was_free = self.release.wait(timeout=2)
        return []


def public_method_names() -> list[str]:
    names = [name for name, member in inspect.getmembers(InfluxClient, inspect.isfunction) if name[0] != "_"]
    return [name for name in names if name not in BLOCKING_METHODS_THAT_STAY_SYNCHRONOUS]


def test_every_public_method_that_talks_to_influxdb_can_be_awaited() -> None:
    names = public_method_names()
    assert "write_print_job" in names
    for name in names:
        assert inspect.iscoroutinefunction(getattr(InfluxClient, name)), name


async def test_a_slow_query_runs_on_a_worker_thread_and_leaves_the_event_loop_free() -> None:
    release = threading.Event()
    query_api = ThreadRecordingQueryApi(release)
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection(query_api=query_api))
    query = asyncio.create_task(client.query_history(limit=3))
    await asyncio.sleep(0)
    release.set()
    await query
    assert query_api.loop_was_free
    assert query_api.thread_id != threading.get_ident()


async def test_the_history_between_two_moments_asks_influxdb_for_that_period_only() -> None:
    query_api = RecordingQueryApi()
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection(query_api=query_api))
    await client.query_history_between(
        datetime(2026, 10, 28, 12, 0, 0, tzinfo=UTC), datetime(2026, 10, 28, 15, 30, 0, tzinfo=UTC)
    )
    assert "range(start: 2026-10-28T12:00:00Z, stop: 2026-10-28T15:30:00Z)" in query_api.flux
    assert "limit(" not in query_api.flux


async def test_the_paged_history_asks_for_the_limit_and_the_offset() -> None:
    query_api = RecordingQueryApi()
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection(query_api=query_api))
    await client.query_history(limit=7, offset=14)
    assert "limit(n: 7, offset: 14)" in query_api.flux


async def test_the_filename_in_the_end_time_query_is_escaped() -> None:
    query_api = RecordingQueryApi()
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection(query_api=query_api))
    await client.query_by_end_time('a"b\\c.gcode', 0)
    assert 'r.filename == "a\\"b\\\\c.gcode"' in query_api.flux


async def test_the_print_found_by_its_end_time_is_the_first_record() -> None:
    records = [FakeRecord({"filename": "a.gcode"}), FakeRecord({"filename": "b.gcode"})]
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection(query_api=RecordingQueryApi(records)))
    found = await client.query_by_end_time("a.gcode", 0)
    assert found is not None
    assert found["filename"] == "a.gcode"


async def test_no_print_found_by_its_end_time_is_none() -> None:
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection())
    assert await client.query_by_end_time("a.gcode", 0) is None


async def test_deleting_a_print_removes_the_records_of_that_file_ten_minutes_around_its_end() -> None:
    connection = FakeInfluxConnection()
    client = InfluxClient(isolated_settings(), connection=connection)
    end = datetime(2026, 1, 2, 12, 0, tzinfo=UTC)
    await client.delete_print_job(end, 'a "quoted"\\name.gcode')
    ((start, stop, predicate, keywords),) = connection.delete.deletes
    assert (start, stop) == (end - timedelta(minutes=10), end + timedelta(minutes=10))
    assert predicate == '_measurement="print_job" AND filename="a \\"quoted\\"\\\\name.gcode"'
    assert keywords["bucket"] == client._bucket


async def test_the_history_count_is_the_value_of_the_first_record_or_zero() -> None:
    counted = InfluxClient(
        isolated_settings(), connection=FakeInfluxConnection(query_api=RecordingQueryApi([FakeRecord({"_value": 42})]))
    )
    empty = InfluxClient(isolated_settings(), connection=FakeInfluxConnection())
    assert await counted.count_history() == 42
    assert await empty.count_history() == 0


async def test_the_average_price_is_the_mean_of_the_window_or_none_without_data() -> None:
    averaged = InfluxClient(
        isolated_settings(),
        connection=FakeInfluxConnection(query_api=RecordingQueryApi([FakeRecord({"_value": 0.25})])),
    )
    empty = InfluxClient(isolated_settings(), connection=FakeInfluxConnection())
    moment = datetime(2026, 1, 2, tzinfo=UTC)
    assert await averaged.query_avg_price_between(moment, moment) == 0.25
    assert await empty.query_avg_price_between(moment, moment) is None


async def test_the_oldest_electricity_price_is_the_time_of_its_first_record_or_none() -> None:
    first = datetime(2025, 5, 6, 7, 8, tzinfo=UTC)
    found = InfluxClient(
        isolated_settings(),
        connection=FakeInfluxConnection(query_api=RecordingQueryApi([FakeRecord({"_value": 0.2}, moment=first)])),
    )
    empty = InfluxClient(isolated_settings(), connection=FakeInfluxConnection())
    assert await found.oldest_electricity_price() == first
    assert await empty.oldest_electricity_price() is None
