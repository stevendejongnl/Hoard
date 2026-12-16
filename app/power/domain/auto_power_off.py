"""The rules of the auto power-off: its settings, what counts as busy and what it shows."""

from dataclasses import dataclass, field, fields
from typing import Any

from app.shared.domain.print_state import BUSY_PRINT_STATES

COOL_BELOW_CELSIUS = 45.0
DEFAULT_IDLE_MINUTES = 30
MAX_IDLE_MINUTES = 24 * 60
HEATERS = ("extruder", "heater_bed")


class InvalidAutoPowerOffSettingsError(ValueError):
    """An idle time that makes no sense."""


@dataclass(frozen=True)
class AutoPowerOffSettings:
    enabled: bool = True
    idle_minutes: int = DEFAULT_IDLE_MINUTES


def build_auto_power_off_settings(values: dict[str, Any]) -> AutoPowerOffSettings:
    """The defaults with the given values on top. Values that are not settings are ignored."""
    known = {field.name for field in fields(AutoPowerOffSettings)}
    settings = AutoPowerOffSettings(**{key: value for key, value in values.items() if key in known})
    if not 1 <= settings.idle_minutes <= MAX_IDLE_MINUTES:
        raise InvalidAutoPowerOffSettingsError("The idle time is between 1 minute and 24 hours")
    return settings


@dataclass(frozen=True)
class PrinterActivity:
    print_state: str
    heater_temperatures: list[float] = field(default_factory=list)
    switch_on: bool = True
    heaters_known: bool = True


@dataclass(frozen=True)
class AutoPowerOffStatus:
    enabled: bool
    off_at: float | None


def is_busy(activity: PrinterActivity) -> bool:
    if activity.print_state in BUSY_PRINT_STATES:
        return True
    return any(temperature >= COOL_BELOW_CELSIUS for temperature in activity.heater_temperatures)
