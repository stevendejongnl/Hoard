"""The one file of the power context that sees all its layers: the rest of the app imports this file and the contracts.

The database runs the schema step of the power context. The composition root builds the settings store and service, the
power sequence and the auto power-off from the settings of the app.
"""

import time
from collections.abc import Callable
from functools import partial
from typing import Any

import httpx

from app.power.application.auto_power_off import AutoPowerOff, read_printer_activity
from app.power.application.auto_power_off_settings import AutoPowerOffSettingsService
from app.power.application.configured_switches import configured_switches, find_printer_switch
from app.power.application.power_sequence import PowerSequence
from app.power.infrastructure.home_assistant_switches import HomeAssistantSwitches
from app.power.infrastructure.in_memory_auto_power_off_settings import InMemoryAutoPowerOffSettingsStore
from app.power.infrastructure.schema import create_power_schema
from app.power.infrastructure.sqlite_auto_power_off_settings import SqliteAutoPowerOffSettingsStore
from app.power.interface.auto_power_off_routes import router as auto_power_off_router
from app.power.interface.power_sequence_routes import router as power_sequence_router
from app.power.interface.switch_routes import power_on_for_print
from app.power.interface.switch_routes import router as switch_router
from app.shared.application.ports import Clock


def build_power_sequence(klipper: Any, power: Any, reader: Any, event_hub: Any, app_settings: Any) -> PowerSequence:
    return PowerSequence(
        partial(configured_switches, app_settings),
        switches=HomeAssistantSwitches(reader, app_settings),
        klipper=klipper,
        printer_power=power,
        read_print_state=lambda: event_hub.last_value("printer_state").get("state", "standby"),
    )


def build_auto_power_off(
    settings_service: AutoPowerOffSettingsService,
    klipper: Any,
    power: Any,
    event_hub: Any,
    app_settings: Any,
    http_client_factory: Callable[..., httpx.AsyncClient] = httpx.AsyncClient,
    clock: Clock = time.time,
) -> AutoPowerOff:
    """What it reads, and the one switch it cuts."""
    switches = HomeAssistantSwitches(None, app_settings, http_client_factory)

    async def read_activity():
        return await read_printer_activity(
            klipper, lambda: event_hub.last_value("printer_state"), lambda: event_hub.last_value("power")
        )

    async def power_off() -> None:
        """Only the printer's own switch: what it needs, such as the Pi, stays on."""
        await switches.turn_off(find_printer_switch(app_settings))
        power.note_power_cut()

    return AutoPowerOff(read_activity, settings_service.load, power_off, clock)


__all__ = [
    "auto_power_off_router",
    "power_on_for_print",
    "power_sequence_router",
    "switch_router",
    "InMemoryAutoPowerOffSettingsStore",
    "SqliteAutoPowerOffSettingsStore",
    "build_auto_power_off",
    "build_power_sequence",
    "create_power_schema",
]
