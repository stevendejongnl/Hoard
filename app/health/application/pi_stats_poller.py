"""Publishes the load, temperature, memory and disk use of the printer's host."""

import asyncio
import logging
from typing import Any

from app.health.application.ports import ProcessStatsSource
from app.shared.application.ports import EventPublisher, Sleep

log = logging.getLogger(__name__)

PI_STATS_SECONDS = 30


async def read_disk_usage_percent(stats_source: ProcessStatsSource) -> float:
    try:
        directory = await stats_source.get("/server/files/directory?path=gcodes")
        usage = directory.get("disk_usage", {})
        total = usage.get("total", 0)
        if not total:
            return 0.0
        return round(usage.get("used", 0) / total * 100, 1)
    except Exception:
        return 0.0


def build_pi_stats_payload(data: dict[str, Any], disk_percent: float) -> dict[str, Any]:
    memory = data.get("system_memory", {})
    memory_total = memory.get("total", 1)
    memory_used = memory.get("used", 0)
    cpu_usage = data.get("system_cpu_usage", {})
    cpu_load = cpu_usage.get("cpu", 0) if isinstance(cpu_usage, dict) else 0
    return {
        "cpu_temp": round(data.get("cpu_temp", 0), 1),
        "cpu_load": round(cpu_load, 1),
        "memory_pct": round(memory_used / memory_total * 100, 1) if memory_total else 0,
        "disk_pct": disk_percent,
        "uptime_s": int(data.get("system_uptime", 0)),
    }


async def poll_pi_stats(
    interval: int = PI_STATS_SECONDS,
    *,
    stats_source: ProcessStatsSource,
    event_publisher: EventPublisher,
    sleep: Sleep = asyncio.sleep,
) -> None:
    while True:
        try:
            data = await stats_source.get_proc_stats()
            disk_percent = await read_disk_usage_percent(stats_source)
            await event_publisher.broadcast("pi_stats", build_pi_stats_payload(data, disk_percent))
        except Exception as exc:
            log.warning("Pi stats poll error: %s", exc)
        await sleep(interval)
