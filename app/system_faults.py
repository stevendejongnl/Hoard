"""Watches the printer's host for faults and keeps a history of them."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.health.contracts import Fault, detect_faults
from app.power.contracts import without_expected_faults
from app.system_readings import read_host

log = logging.getLogger(__name__)

FAULT_CHECK_SECONDS = 30


async def check_system_faults(
    read_readings: Callable[[], Awaitable[dict[str, Any]]],
    database: Any,
    event_hub: Any,
    clock: Callable[[], float] = time.time,
    read_extra_faults: Callable[[], list[Fault]] = list,
    is_expected_off: Callable[[], bool] = lambda: False,
) -> None:
    detected = without_expected_faults(detect_faults(await read_readings()), is_expected_off())
    faults = [*detected, *read_extra_faults()]
    await database.record_system_faults(faults, now=int(clock()))
    await database.prune_system_faults()
    await event_hub.broadcast("system_faults", {"active_count": len(faults)})


async def watch_system_faults(
    database: Any,
    moonraker_client: Any,
    is_expected_off: Callable[[], bool],
    interval: int = FAULT_CHECK_SECONDS,
    *,
    event_hub: Any,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    read_extra_faults: Callable[[], list[Fault]] = list,
) -> None:
    """Runs all the time, so a fault that clears overnight is still in the history."""

    async def read_readings() -> dict[str, Any]:
        return await read_host(moonraker_client)

    while True:
        try:
            await check_system_faults(
                read_readings, database, event_hub, read_extra_faults=read_extra_faults, is_expected_off=is_expected_off
            )
        except Exception as exc:
            log.warning("System fault check error: %s", exc)
        await sleep(interval)
