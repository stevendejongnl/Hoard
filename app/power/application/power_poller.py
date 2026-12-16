"""The power reading of the house: the poller that broadcasts watts, price and switch state, and the reader of the last
switch state that it broadcast."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.shared.application.ports import Sleep

log = logging.getLogger(__name__)

POWER_POLL_SECONDS = 30
UNKNOWN_SWITCH_STATE = "unknown"


async def poll_power(
    interval: int = POWER_POLL_SECONDS,
    *,
    home_assistant: Any,
    event_hub: Any,
    read_switch_state: Callable[[], Awaitable[str]] | None = None,
    sleep: Sleep = asyncio.sleep,
) -> None:
    """Runs all the time: broadcasts the power event, and logs a failed reading without stopping."""
    while True:
        try:
            watts = await home_assistant.get_current_power()
            price = await home_assistant.get_current_price()
            switch = await switch_state_or_unknown(read_switch_state or home_assistant.get_printer_switch_state)
            await event_hub.broadcast("power", {"watts": watts, "eur_per_kwh": price, "switch": switch})
        except Exception as exc:
            log.warning("HA poll error: %s", exc)
        await sleep(interval)


async def switch_state_or_unknown(read_switch_state: Callable[[], Awaitable[str]]) -> str:
    try:
        return await read_switch_state()
    except Exception:
        return UNKNOWN_SWITCH_STATE


def read_switch_state_from_hub(event_hub: Any) -> Callable[[], Awaitable[str]]:
    """A reader of the switch state that the power poller broadcast last."""

    async def read_printer_switch_state() -> str:
        return event_hub.last_value("power").get("switch", UNKNOWN_SWITCH_STATE)

    return read_printer_switch_state
