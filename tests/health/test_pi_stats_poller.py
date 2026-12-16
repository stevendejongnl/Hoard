import asyncio
from typing import Any

from app.health.application.pi_stats_poller import poll_pi_stats
from tests.health.health_fakes import OnePassSleep, RecordingPublisher


class FakeStatsSource:
    def __init__(self, proc_stats: Any, directory: Any) -> None:
        self.proc_stats = proc_stats
        self.directory = directory
        self.queries: list[tuple[str, dict[str, Any]]] = []

    async def get_proc_stats(self) -> dict[str, Any]:
        if isinstance(self.proc_stats, Exception):
            raise self.proc_stats
        return self.proc_stats

    async def get(self, path: str, **params: Any) -> Any:
        self.queries.append((path, params))
        if isinstance(self.directory, Exception):
            raise self.directory
        return self.directory


async def run_pi_stats(moonraker: FakeStatsSource) -> list[tuple[str, dict[str, Any]]]:
    publisher = RecordingPublisher()
    try:
        await poll_pi_stats(30, stats_source=moonraker, event_publisher=publisher, sleep=OnePassSleep(0))
    except asyncio.CancelledError:
        pass
    return publisher.broadcasts


async def test_the_pi_stats_are_rounded_and_the_disk_use_is_a_percentage() -> None:
    moonraker = FakeStatsSource(
        {
            "cpu_temp": 45.66,
            "system_memory": {"total": 1000, "used": 250},
            "system_cpu_usage": {"cpu": 12.34},
            "system_uptime": 99.9,
        },
        {"disk_usage": {"total": 200, "used": 50}},
    )
    assert await run_pi_stats(moonraker) == [
        (
            "pi_stats",
            {"cpu_temp": 45.7, "cpu_load": 12.3, "memory_pct": 25.0, "disk_pct": 25.0, "uptime_s": 99},
        )
    ]
    assert moonraker.queries == [("/server/files/directory?path=gcodes", {})]


async def test_pi_stats_without_data_are_zero_and_a_failing_disk_query_gives_zero_disk() -> None:
    moonraker = FakeStatsSource({"system_cpu_usage": 5, "system_memory": {"total": 0}}, RuntimeError("down"))
    assert await run_pi_stats(moonraker) == [
        ("pi_stats", {"cpu_temp": 0, "cpu_load": 0, "memory_pct": 0, "disk_pct": 0.0, "uptime_s": 0})
    ]


async def test_pi_stats_without_disk_size_give_zero_disk() -> None:
    moonraker = FakeStatsSource({}, {"disk_usage": {"total": 0, "used": 5}})
    ((_, payload),) = await run_pi_stats(moonraker)
    assert payload["disk_pct"] == 0.0


async def test_a_failing_proc_stats_request_broadcasts_nothing() -> None:
    assert await run_pi_stats(FakeStatsSource(RuntimeError("down"), {})) == []


async def test_a_failing_proc_stats_request_is_logged_and_the_next_round_follows_after_thirty_seconds(caplog) -> None:
    sleep = OnePassSleep(0)
    try:
        await poll_pi_stats(
            stats_source=FakeStatsSource(RuntimeError("moonraker is down"), {}),
            event_publisher=RecordingPublisher(),
            sleep=sleep,
        )
    except asyncio.CancelledError:
        pass
    assert sleep.seconds == [30]
    assert "Pi stats poll error: moonraker is down" in caplog.text
