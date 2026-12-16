"""The duration, filament and cost of a print that is linked to a project."""

from dataclasses import dataclass
from typing import Any


@dataclass
class PrintStats:
    duration_s: float | None = None
    filament_g: float | None = None
    cost_total: float | None = None


def first_cost_of_file(history: list[dict[str, Any]], filename: str) -> float | None:
    """The cost of the first row of the history for the file name; no file name gives no cost."""
    if not filename:
        return None
    for point in history:
        if point.get("filename") == filename:
            return point.get("cost_total")
    return None
