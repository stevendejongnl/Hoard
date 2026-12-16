"""The project as the rest of the app sees it."""

from typing import Any


def fresh_project(row: dict[str, Any]) -> dict[str, Any]:
    """A project that was just made has no prints, files or links and no cover."""
    return {
        **row,
        "print_count": 0,
        "total_duration_s": None,
        "total_cost": None,
        "total_filament_g": None,
        "files": [],
        "links": [],
        "prints": [],
        "cover_url": None,
        "cover_link_id": None,
    }
