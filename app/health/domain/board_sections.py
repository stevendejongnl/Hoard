"""One section for every control board."""

from typing import Any

from app.health.domain.host_objects import BOARD_PREFIX
from app.health.domain.section_rows import Row, Section, create_section, humanize_name, object_kind


def build_board(name: str, board: dict[str, Any]) -> Section | None:
    constants = board.get("mcu_constants", {})
    rows: list[Row] = [
        ("microcontroller", "Microcontroller", constants.get("MCU")),
        ("firmware", "Firmware", board.get("mcu_version")),
        ("build", "Build", board.get("mcu_build_versions")),
    ]
    rows += [(f"stats_{key}", humanize_name(key), value) for key, value in board.get("last_stats", {}).items()]
    rows += [(f"constant_{key}", key, value) for key, value in constants.items() if key != "MCU"]
    suffix = name.removeprefix(BOARD_PREFIX).strip()
    return create_section(f"board.{name}", f"Control board: {suffix}" if suffix else "Control board", rows)


def build_boards(readings: dict[str, Any]) -> list[Section | None]:
    boards = readings.get("objects", {})
    return [build_board(name, board) for name, board in boards.items() if object_kind(name) == BOARD_PREFIX]
