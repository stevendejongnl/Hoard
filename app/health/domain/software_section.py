"""The section about the versions and the state of Klipper and Moonraker."""

from typing import Any

from app.health.domain.section_rows import Row, Section, create_section


def build_software(readings: dict[str, Any]) -> Section | None:
    server_info = readings.get("server_info", {})
    printer_info = readings.get("printer_info", {})
    rows: list[Row] = [
        ("klipper", "Klipper", printer_info.get("software_version")),
        ("klipper_state", "Klipper state", printer_info.get("state") or server_info.get("klippy_state")),
        ("klipper_message", "Klipper message", printer_info.get("state_message")),
        ("moonraker", "Moonraker", server_info.get("moonraker_version")),
        ("moonraker_api", "Moonraker API", server_info.get("api_version_string")),
    ]
    return create_section("software", "Software", rows)
