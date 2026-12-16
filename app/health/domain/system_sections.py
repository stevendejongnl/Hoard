"""Turns what Moonraker and Klipper report into sections of rows, for any hardware.

A row exists only when its value was reported, so a value such as under-voltage shows up on a host that has
it and nowhere else, and every extra board, sensor or driver gets its rows without further code.
"""

from collections.abc import Callable
from typing import Any

from app.health.domain.board_sections import build_boards
from app.health.domain.driver_section import build_drivers
from app.health.domain.fan_section import build_fans
from app.health.domain.filament_section import build_filament
from app.health.domain.host_section import build_host
from app.health.domain.motion_section import build_motion
from app.health.domain.network_section import build_network
from app.health.domain.section_rows import Section
from app.health.domain.service_section import build_services
from app.health.domain.software_section import build_software
from app.health.domain.storage_section import build_storage
from app.health.domain.temperature_section import build_temperatures

SINGLE_SECTION_BUILDERS: tuple[Callable[[dict[str, Any]], Section | None], ...] = (
    build_host,
    build_software,
    build_temperatures,
    build_drivers,
    build_fans,
    build_motion,
    build_filament,
    build_storage,
    build_network,
    build_services,
)


def build_sections(readings: dict[str, Any]) -> list[Section]:
    """Host and software first, then the boards, then the rest; a section with nothing reported is left out."""
    single_sections = [build(readings) for build in SINGLE_SECTION_BUILDERS]
    sections = [*single_sections[:2], *build_boards(readings), *single_sections[2:]]
    return [section for section in sections if section is not None]
