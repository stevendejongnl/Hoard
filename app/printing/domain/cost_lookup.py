"""Which cost record belongs to a print: the one of its file at or near the minute the print ended."""

from datetime import datetime
from typing import Any

NEIGHBOUR_MINUTES = 5

CostIndex = dict[tuple[str, int], dict[str, Any]]


def read_minute(iso: str) -> int:
    try:
        return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()) // 60
    except Exception:
        return 0


def index_costs_by_file_and_minute(rows: list[dict[str, Any]]) -> CostIndex:
    return {(row.get("filename", ""), read_minute(row.get("time", ""))): row for row in rows}


def find_cost(costs: CostIndex, filename: str, minute: int) -> dict[str, Any] | None:
    """The cost of the print at its end minute, else the nearest one within five minutes (earlier first)."""
    cost = costs.get((filename, minute))
    if cost:
        return cost
    for distance in range(1, NEIGHBOUR_MINUTES + 1):
        for neighbour in (minute - distance, minute + distance):
            cost = costs.get((filename, neighbour))
            if cost:
                return cost
    return None


def find_earliest_cost(costs: CostIndex, filename: str, minute: int) -> dict[str, Any] | None:
    """The first cost within five minutes of the end minute, from the earliest minute on."""
    for offset in range(-NEIGHBOUR_MINUTES, NEIGHBOUR_MINUTES + 1):
        cost = costs.get((filename, minute + offset))
        if cost:
            return cost
    return None
