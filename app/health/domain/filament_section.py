"""The section about the filament sensors."""

from typing import Any

from app.health.domain.host_objects import FILAMENT_PREFIXES
from app.health.domain.section_rows import Row, Section, create_section, humanize_name, objects_of_kinds


def format_filament_sensor(sensor: dict[str, Any]) -> str:
    if not sensor.get("enabled", True):
        return "Disabled"
    return "Filament detected" if sensor.get("filament_detected") else "No filament"


def build_filament(readings: dict[str, Any]) -> Section | None:
    sensors = objects_of_kinds(readings, FILAMENT_PREFIXES)
    rows: list[Row] = [(name, humanize_name(name), format_filament_sensor(sensor)) for name, sensor in sensors]
    return create_section("filament", "Filament sensors", rows)
