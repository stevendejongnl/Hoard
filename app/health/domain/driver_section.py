"""The section about the stepper drivers."""

from typing import Any

from app.health.domain.host_objects import DRIVER_PREFIXES
from app.health.domain.section_rows import Row, Section, create_section, humanize_name, objects_of_kinds
from app.health.domain.value_formats import format_with_unit


def driver_rows(name: str, driver: dict[str, Any]) -> list[Row]:
    label = humanize_name(name)
    faults = ", ".join(sorted(driver.get("drv_status") or {}))
    return [
        (f"{name}_temperature", f"{label} temperature", format_with_unit(driver.get("temperature"), "°C")),
        (f"{name}_run_current", f"{label} run current", format_with_unit(driver.get("run_current"), "A", 2)),
        (f"{name}_hold_current", f"{label} hold current", format_with_unit(driver.get("hold_current"), "A", 2)),
        (f"{name}_status", f"{label} status", faults),
    ]


def build_drivers(readings: dict[str, Any]) -> Section | None:
    rows: list[Row] = []
    for name, driver in objects_of_kinds(readings, DRIVER_PREFIXES):
        rows += driver_rows(name, driver)
    return create_section("drivers", "Stepper drivers", rows)
