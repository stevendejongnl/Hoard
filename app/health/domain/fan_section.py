"""The section about the fans."""

from typing import Any

from app.health.domain.host_objects import FAN_PREFIXES
from app.health.domain.section_rows import Section, create_section, humanize_name, objects_of_kinds
from app.health.domain.value_formats import as_number


def format_fan(fan: dict[str, Any]) -> str | None:
    fraction = as_number(fan.get("speed"))
    if fraction is None:
        return None
    speed = f"{fraction * 100:.0f} %"
    rpm = as_number(fan.get("rpm"))
    return speed if rpm is None else f"{speed} · {rpm:.0f} RPM"


def build_fans(readings: dict[str, Any]) -> Section | None:
    fans = objects_of_kinds(readings, FAN_PREFIXES)
    return create_section("fans", "Fans", [(name, humanize_name(name), format_fan(fan)) for name, fan in fans])
