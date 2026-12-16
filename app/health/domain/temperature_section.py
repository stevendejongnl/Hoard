"""The section about every temperature sensor and heater."""

from typing import Any

from app.health.domain.host_objects import TEMPERATURE_PREFIXES
from app.health.domain.section_rows import Row, Section, create_section, humanize_name, objects_of_kinds
from app.health.domain.value_formats import as_number, format_with_unit


def format_temperature(sensor: dict[str, Any]) -> str | None:
    temperature = format_with_unit(sensor.get("temperature"), "°C")
    target = as_number(sensor.get("target"))
    if temperature is None or target is None:
        return temperature
    return f"{temperature} / {target:.0f} °C"


def build_temperatures(readings: dict[str, Any]) -> Section | None:
    sensors = objects_of_kinds(readings, TEMPERATURE_PREFIXES)
    rows: list[Row] = [(name, humanize_name(name), format_temperature(sensor)) for name, sensor in sensors]
    return create_section("temperatures", "Temperatures", rows)
