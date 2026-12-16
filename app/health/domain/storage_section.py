"""The section about the storage of the host."""

from typing import Any

from app.health.domain.section_rows import Section, create_section, humanize_name


def build_storage(readings: dict[str, Any]) -> Section | None:
    storage = readings.get("system_info", {}).get("sd_info", {})
    return create_section("storage", "Storage", [(key, humanize_name(key), value) for key, value in storage.items()])
