"""Asks the printer for its state now and then, in case a status update was missed."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.printing.application.ports import PrinterStatusSource

log = logging.getLogger(__name__)


async def poll_printer_state(
    interval: int = 10,
    *,
    moonraker_client: PrinterStatusSource,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Poll Moonraker REST every 10s as a fallback so live status is always accurate.

    The WS subscription handles real-time diffs; this catches missed transitions
    (e.g. when subscription is set up while printer is already printing).
    """
    while True:
        await sleep(interval)
        try:
            result = await moonraker_client.get(
                "/printer/objects/query",
                print_stats="",
                display_status="",
                extruder="",
                heater_bed="",
            )
            status = result.get("status", {})
            if status:
                await hand_status_to_handlers(moonraker_client, status)
        except Exception as exc:
            log.warning("Printer state poll error: %s", exc)


async def hand_status_to_handlers(moonraker_client: PrinterStatusSource, status: dict[str, Any]) -> None:
    for handler in moonraker_client.handlers_for("notify_status_update"):
        try:
            await handler([status])
        except Exception as exc:
            log.warning("Printer state handler error: %s", exc)
