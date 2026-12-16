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


def sum_of(values: list[float]) -> float | None:
    return sum(values) if values else None


def mean_of(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def present_values(prints: list[dict[str, Any]], column: str) -> list[float]:
    return [row[column] for row in prints if row.get(column) is not None]


def summarise_prints(prints: list[dict[str, Any]]) -> dict[str, Any]:
    """The totals of the prints made for a project or from one of its files: what an empty column leaves out."""
    durations = present_values(prints, "duration_s")
    costs = present_values(prints, "cost_total")
    return {
        "print_count": len(prints),
        "total_duration_s": sum_of(durations),
        "avg_duration_s": mean_of(durations),
        "max_duration_s": max(durations) if durations else None,
        "total_cost": sum_of(costs),
        "avg_cost": mean_of(costs),
        "total_filament_g": sum_of(present_values(prints, "filament_g")),
    }


def summarise_file_prints(prints: list[dict[str, Any]]) -> dict[str, Any]:
    summary = summarise_prints(prints)
    return {key: summary[key] for key in ("print_count", "total_duration_s", "total_cost", "total_filament_g")}
