"""The faults in memory, for a test or an app that keeps nothing."""

from collections.abc import Mapping, Sequence
from typing import Any

STORED_FIELDS = ("key", "severity", "source", "title", "detail")


def newest_first(row: dict[str, Any]) -> tuple[int, int]:
    return (-row["first_seen"], -row["id"])


class InMemorySystemFaultRepository:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.last_identifier = 0

    async def record_system_faults(self, faults: Sequence[Mapping[str, Any]], now: int) -> None:
        self.clear_gone_faults({fault["key"] for fault in faults}, now)
        for fault in faults:
            self.save_fault(fault, now)

    def open_rows(self) -> list[dict[str, Any]]:
        return [row for row in self.rows if row["cleared_at"] is None]

    def clear_gone_faults(self, keys: set[str], now: int) -> None:
        for row in self.open_rows():
            if row["key"] not in keys:
                row["cleared_at"] = now

    def save_fault(self, fault: Mapping[str, Any], now: int) -> None:
        for row in self.open_rows():
            if row["key"] == fault["key"]:
                row.update(last_seen=now, detail=fault["detail"])
                return
        self.add_fault(fault, now)

    def add_fault(self, fault: Mapping[str, Any], now: int) -> None:
        self.last_identifier += 1
        stored = {field: fault[field] for field in STORED_FIELDS}
        self.rows.append(
            {**stored, "id": self.last_identifier, "first_seen": now, "last_seen": now, "cleared_at": None}
        )

    async def list_system_faults(self, limit: int = 100) -> list[dict[str, Any]]:
        return [dict(row) for row in sorted(self.rows, key=newest_first)[:limit]]

    async def prune_system_faults(self, keep: int = 500) -> None:
        newest = {row["id"] for row in sorted(self.rows, key=newest_first)[:keep]}
        self.rows = [row for row in self.rows if row["cleared_at"] is None or row["id"] in newest]
