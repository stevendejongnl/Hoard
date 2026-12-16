"""Asks the printer's host everything the system page and the fault watcher need."""

import asyncio
from typing import Any

from app.health.application.ports import HostReadingsSource
from app.health.domain.host_objects import is_shown_object

HOST_READINGS = {
    "system_info": ("/machine/system_info", "system_info"),
    "proc_stats": ("/machine/proc_stats", None),
    "server_info": ("/server/info", None),
    "printer_info": ("/printer/info", None),
}


async def read_part(source: HostReadingsSource, path: str, inner_key: str | None = None) -> dict[str, Any] | None:
    """One answer of the printer's host, or None: a part that fails must not hide the other parts."""
    answer = await source.read(path)
    if answer is None:
        return None
    return answer.get(inner_key, {}) if inner_key else answer


async def read_objects(source: HostReadingsSource) -> dict[str, Any]:
    listing = await source.read("/printer/objects/list")
    names = [name for name in (listing or {}).get("objects", []) if is_shown_object(name)]
    if not names:
        return {}
    answer = await source.read("/printer/objects/query", **dict.fromkeys(names, ""))
    return (answer or {}).get("status", {})


async def read_host(source: HostReadingsSource) -> dict[str, Any]:
    """What the host reports; the key "reachable" says whether anything answered at all."""
    keys = list(HOST_READINGS)
    answers = await asyncio.gather(*(read_part(source, *HOST_READINGS[key]) for key in keys))
    readings: dict[str, Any] = {key: answer for key, answer in zip(keys, answers, strict=True) if answer is not None}
    reachable = bool(readings)
    readings["objects"] = await read_objects(source) if reachable else {}
    readings["reachable"] = reachable
    return readings
