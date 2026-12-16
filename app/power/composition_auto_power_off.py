"""Builds the auto power-off from the settings of the app: what it reads, and the one switch it cuts."""

import time
from collections.abc import Callable
from typing import Any

import httpx

from app.power.application.auto_power_off import AutoPowerOff, read_printer_activity
from app.power.domain.auto_power_off import AutoPowerOffSettings, build_auto_power_off_settings
from app.power.domain.switches import read_switch_definitions
from app.power.infrastructure.home_assistant_switches import HomeAssistantSwitches


def build_auto_power_off(
    database: Any,
    klipper: Any,
    power: Any,
    event_hub: Any,
    app_settings: Any,
    http_client_factory: Callable[..., httpx.AsyncClient] = httpx.AsyncClient,
    clock: Callable[[], float] = time.time,
) -> AutoPowerOff:
    switches = HomeAssistantSwitches(None, app_settings, http_client_factory)

    async def read_activity():
        return await read_printer_activity(
            klipper, lambda: event_hub.last_value("printer_state"), lambda: event_hub.last_value("power")
        )

    async def load_settings() -> AutoPowerOffSettings:
        return build_auto_power_off_settings(await database.get_auto_power_off_settings())

    async def power_off() -> None:
        """Only the printer's own switch: what it needs, such as the Pi, stays on."""
        definitions = read_switch_definitions(app_settings.ha_switches, app_settings.ha_power_switch)
        printer = next(definition for definition in definitions if definition.is_printer)
        await switches.turn_off(printer)
        power.note_power_cut()

    return AutoPowerOff(read_activity, load_settings, power_off, clock)
