"""The switches of the setting of the app: the definitions, one by key and the printer's own."""

from typing import Protocol

from app.power.domain.switches import SwitchDefinition, read_switch_definitions


class SwitchSettings(Protocol):
    ha_switches: str
    ha_power_switch: str


def configured_switches(app_settings: SwitchSettings) -> list[SwitchDefinition]:
    return read_switch_definitions(app_settings.ha_switches, app_settings.ha_power_switch)


def find_switch(key: str, app_settings: SwitchSettings) -> SwitchDefinition | None:
    return next((definition for definition in configured_switches(app_settings) if definition.key == key), None)


def find_printer_switch(app_settings: SwitchSettings) -> SwitchDefinition:
    return next(definition for definition in configured_switches(app_settings) if definition.is_printer)
