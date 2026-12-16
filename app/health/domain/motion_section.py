"""The section about the toolhead."""

from typing import Any

from app.health.domain.section_rows import Row, Section, create_section
from app.health.domain.value_formats import format_with_unit


def build_motion(readings: dict[str, Any]) -> Section | None:
    toolhead = readings.get("objects", {}).get("toolhead", {})
    rows: list[Row] = [
        ("homed_axes", "Homed axes", toolhead.get("homed_axes")),
        ("max_velocity", "Maximum velocity", format_with_unit(toolhead.get("max_velocity"), "mm/s", 0)),
        ("max_accel", "Maximum acceleration", format_with_unit(toolhead.get("max_accel"), "mm/s²", 0)),
    ]
    return create_section("motion", "Motion", rows)
