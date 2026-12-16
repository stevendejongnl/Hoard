"""Watches the printer's host for faults and keeps a history of them."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.health.application.host_reader import read_host
from app.health.application.ports import ExpectedOffReader, HostReadingsSource, SystemFaultRecorder
from app.health.domain.fault_detectors import detect_faults
from app.health.domain.system_fault import Fault
from app.power.contracts import without_expected_faults
from app.shared.application.ports import Clock, EventPublisher, Sleep

log = logging.getLogger(__name__)

FAULT_CHECK_SECONDS = 30


async def check_system_faults(
    read_readings: Callable[[], Awaitable[dict[str, Any]]],
    repository: SystemFaultRecorder,
    event_publisher: EventPublisher,
    clock: Clock = time.time,
    read_extra_faults: Callable[[], list[Fault]] = list,
    is_expected_off: ExpectedOffReader = lambda: False,
) -> None:
    detected = without_expected_faults(detect_faults(await read_readings()), is_expected_off())
    faults = [*detected, *read_extra_faults()]
    await repository.record_system_faults(faults, now=int(clock()))
    await repository.prune_system_faults()
    await event_publisher.broadcast("system_faults", {"active_count": len(faults)})


async def watch_system_faults(
    repository: SystemFaultRecorder,
    host_readings: HostReadingsSource,
    is_expected_off: ExpectedOffReader,
    interval: int = FAULT_CHECK_SECONDS,
    *,
    event_publisher: EventPublisher,
    sleep: Sleep = asyncio.sleep,
    clock: Clock = time.time,
    read_extra_faults: Callable[[], list[Fault]] = list,
) -> None:
    """Runs all the time, so a fault that clears overnight is still in the history."""

    async def read_readings() -> dict[str, Any]:
        return await read_host(host_readings)

    while True:
        try:
            await check_system_faults(
                read_readings,
                repository,
                event_publisher,
                clock=clock,
                read_extra_faults=read_extra_faults,
                is_expected_off=is_expected_off,
            )
        except Exception as exc:
            log.warning("System fault check error: %s", exc)
        await sleep(interval)
