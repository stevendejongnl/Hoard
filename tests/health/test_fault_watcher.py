import asyncio
from typing import Any

import pytest

from app.health.application.fault_watcher import check_system_faults, watch_system_faults
from tests.health.health_fakes import HEALTHY, SilentHost


class RecordingDatabase:
    def __init__(self, failures: int = 0) -> None:
        self.failures = failures
        self.stored: list[tuple[list[dict[str, Any]], int]] = []
        self.pruned = 0

    async def record_system_faults(self, faults: list[dict[str, Any]], now: int) -> None:
        if self.failures:
            self.failures -= 1
            raise RuntimeError("database locked")
        self.stored.append((faults, now))

    async def prune_system_faults(self) -> None:
        self.pruned += 1


class RecordingHub:
    def __init__(self) -> None:
        self.announced: list[tuple[str, Any]] = []

    async def broadcast(self, kind: str, data: Any) -> None:
        self.announced.append((kind, data))


class StopAfter:
    """A sleep that records the waits and cancels the watcher after a number of rounds."""

    def __init__(self, rounds: int) -> None:
        self.rounds = rounds
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)
        if len(self.waits) >= self.rounds:
            raise asyncio.CancelledError


def readings_of(readings: dict[str, Any]):
    async def read_readings() -> dict[str, Any]:
        return readings

    return read_readings


async def test_the_watcher_stores_the_faults_and_announces_how_many_are_active():
    database, hub = RecordingDatabase(), RecordingHub()
    await check_system_faults(readings_of({"reachable": False}), database, hub, clock=lambda: 500.0)
    assert [fault["key"] for fault in database.stored[0][0]] == ["host.unreachable"]
    assert database.stored[0][1] == 500
    assert database.pruned == 1
    assert hub.announced == [("system_faults", {"active_count": 1})]


async def test_the_faults_from_other_sources_are_stored_and_counted_with_the_detected_ones():
    database, hub = RecordingDatabase(), RecordingHub()
    extra = [{"key": "detector.stale", "severity": "warning", "source": "Detector", "title": "Stale", "detail": ""}]
    await check_system_faults(readings_of(HEALTHY), database, hub, read_extra_faults=lambda: extra)
    assert [fault["key"] for fault in database.stored[0][0]] == ["detector.stale"]
    assert hub.announced == [("system_faults", {"active_count": 1})]


async def test_the_watcher_leaves_out_the_klipper_faults_while_the_power_off_is_expected():
    database, hub = RecordingDatabase(), RecordingHub()
    shutdown = {**HEALTHY, "printer_info": {"state": "shutdown", "state_message": "Lost communication with MCU"}}
    await check_system_faults(readings_of(shutdown), database, hub, is_expected_off=lambda: True)
    await check_system_faults(readings_of(shutdown), database, hub, is_expected_off=lambda: False)
    assert [[fault["key"] for fault in faults] for faults, _now in database.stored] == [[], ["klipper.shutdown"]]


async def test_the_loop_checks_the_host_again_after_every_interval():
    database, hub, sleep = RecordingDatabase(), RecordingHub(), StopAfter(rounds=2)
    with pytest.raises(asyncio.CancelledError):
        await watch_system_faults(
            interval=60,
            host_readings=SilentHost(),
            repository=database,
            event_publisher=hub,
            sleep=sleep,
            is_expected_off=lambda: False,
        )
    assert sleep.waits == [60, 60]
    assert [[fault["key"] for fault in faults] for faults, _now in database.stored] == [["host.unreachable"]] * 2


async def test_a_failing_check_is_logged_and_the_loop_goes_on_with_the_next_round():
    database, hub, sleep = RecordingDatabase(failures=1), RecordingHub(), StopAfter(rounds=2)
    with pytest.raises(asyncio.CancelledError):
        await watch_system_faults(
            interval=60,
            host_readings=SilentHost(),
            repository=database,
            event_publisher=hub,
            sleep=sleep,
            is_expected_off=lambda: False,
        )
    assert len(database.stored) == 1
    assert hub.announced == [("system_faults", {"active_count": 1})]


async def test_the_loop_waits_thirty_seconds_and_stamps_the_faults_with_the_clock():
    database, hub, sleep = RecordingDatabase(), RecordingHub(), StopAfter(rounds=1)
    with pytest.raises(asyncio.CancelledError):
        await watch_system_faults(
            database, SilentHost(), lambda: False, event_publisher=hub, sleep=sleep, clock=lambda: 700.0
        )
    assert sleep.waits == [30]
    assert database.stored[0][1] == 700


async def test_a_failing_check_is_written_to_the_log(caplog):
    database, sleep = RecordingDatabase(failures=1), StopAfter(rounds=1)
    with pytest.raises(asyncio.CancelledError):
        await watch_system_faults(database, SilentHost(), lambda: False, event_publisher=RecordingHub(), sleep=sleep)
    assert "System fault check error: database locked" in caplog.text
