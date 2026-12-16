"""Builds the power sequence from the settings of the app: the switches in Home Assistant and the printer's host."""

from functools import partial
from typing import Any

from app.power.application.configured_switches import configured_switches
from app.power.application.power_sequence import PowerSequence
from app.power.infrastructure.home_assistant_switches import HomeAssistantSwitches


def build_power_sequence(klipper: Any, power: Any, reader: Any, event_hub: Any, app_settings: Any) -> PowerSequence:
    return PowerSequence(
        partial(configured_switches, app_settings),
        switches=HomeAssistantSwitches(reader, app_settings),
        klipper=klipper,
        printer_power=power,
        read_print_state=lambda: event_hub.last_value("printer_state").get("state", "standby"),
    )
