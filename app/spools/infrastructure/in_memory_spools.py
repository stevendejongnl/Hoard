"""The spools and their print links in memory: the same answers as the SQLite repository, without a file."""

import time
from collections.abc import Callable
from typing import Any

from app.spools.domain.errors import DuplicateSpoolTagError

SPOOL_COLUMNS = (
    "brand",
    "material",
    "color",
    "color_hex",
    "cost_per_gram",
    "initial_weight_g",
    "current_weight_g",
    "notes",
)


class InMemorySpoolRepository:
    def __init__(self, now: Callable[[], int] = lambda: int(time.time())) -> None:
        self.now = now
        self.spools: dict[int, dict[str, Any]] = {}
        self.links: dict[str, dict[str, Any]] = {}
        self.last_id = 0

    async def get_active_spool(self) -> dict[str, Any] | None:
        return next((dict(spool) for spool in self.spools.values() if spool["active"]), None)

    async def list_spools(self) -> list[dict[str, Any]]:
        return [dict(spool) for spool in self.in_listing_order(list(self.spools.values()))]

    async def search_spools(self, query: str, limit: int) -> list[dict[str, Any]]:
        found = [spool for spool in self.spools.values() if self.matches(spool, query.lower())]
        return [dict(spool) for spool in self.in_listing_order(found)][:limit]

    async def get_spool(self, spool_id: int) -> dict[str, Any] | None:
        spool = self.spools.get(spool_id)
        return dict(spool) if spool else None

    async def find_spool_by_tag(self, tag_id: str) -> dict[str, Any] | None:
        spool = next((spool for spool in self.spools.values() if spool["tag_id"] == tag_id), None)
        return dict(spool) if spool else None

    async def create_spool(self, data: dict[str, Any]) -> dict[str, Any]:
        self.refuse_a_tag_in_use(None, data.get("tag_id"))
        if data.get("active"):
            self.unload_all()
        self.last_id += 1
        spool = {column: data.get(column) for column in SPOOL_COLUMNS}
        spool.update(id=self.last_id, active=data.get("active", 0), tag_id=data.get("tag_id"), created_at=self.now())
        self.spools[self.last_id] = spool
        return dict(spool)

    async def update_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        spool = self.spools.get(spool_id)
        if spool is None or not data:
            return dict(spool) if spool else None
        self.refuse_a_tag_in_use(spool_id, data.get("tag_id"))
        if data.get("active"):
            self.unload_all()
        spool.update(data)
        return dict(spool)

    async def delete_spool(self, spool_id: int) -> bool:
        if any(link["spool_id"] == spool_id for link in self.links.values()):
            return False
        self.spools.pop(spool_id, None)
        return True

    async def note_print_start(self, job_id: str, spool_id: int | None) -> None:
        if job_id in self.links:
            return
        self.links[job_id] = {
            "job_id": job_id,
            "spool_id": spool_id,
            "filament_used_g": 0,
            "awaiting_charge": 1,
            "charged_g": None,
        }

    async def charge_print(self, job_id: str, grams: float) -> bool:
        link = self.links.get(job_id)
        if link is None or not link["awaiting_charge"]:
            return False
        spool = self.spools.get(link["spool_id"])
        link["awaiting_charge"] = 0
        link["charged_g"] = min(grams, spool["current_weight_g"]) if spool else grams
        if spool:
            spool["current_weight_g"] = round(max(0, spool["current_weight_g"] - grams), 2)
        return True

    async def list_jobs_awaiting_charge(self) -> set[str]:
        return {job_id for job_id, link in self.links.items() if link["awaiting_charge"]}

    async def link_print_spool(self, job_id: str, spool_id: int | None, filament_used_g: float) -> None:
        link = self.links.get(job_id)
        if link is None:
            link = {"job_id": job_id, "awaiting_charge": 0, "charged_g": None}
            self.links[job_id] = link
        else:
            self.move_charge(link, spool_id)
        link.update(spool_id=spool_id, filament_used_g=filament_used_g)

    async def list_print_spools(self) -> list[dict[str, Any]]:
        return [
            {"job_id": link["job_id"], "spool_id": link["spool_id"], "filament_used_g": link["filament_used_g"]}
            for link in self.links.values()
        ]

    async def get_print_spool(self, job_id: str) -> dict[str, Any] | None:
        link = self.links.get(job_id)
        if link is None:
            return None
        spool = self.spools.get(link["spool_id"]) or {}
        priced = {column: spool.get(column) for column in ("brand", "material", "color", "color_hex", "cost_per_gram")}
        return {**link, **priced}

    def move_charge(self, link: dict[str, Any], new_spool_id: int | None) -> None:
        """A print that moves to another spool takes the filament it was charged with along."""
        grams = link["charged_g"]
        if not grams or link["spool_id"] == new_spool_id:
            return
        self.add_weight(link["spool_id"], grams)
        self.add_weight(new_spool_id, -grams)

    def add_weight(self, spool_id: int | None, grams: float) -> None:
        spool = self.spools.get(spool_id) if spool_id is not None else None
        if spool:
            spool["current_weight_g"] = round(max(0, spool["current_weight_g"] + grams), 2)

    def unload_all(self) -> None:
        for spool in self.spools.values():
            spool["active"] = 0

    def refuse_a_tag_in_use(self, spool_id: int | None, tag_id: str | None) -> None:
        if tag_id and any(s["tag_id"] == tag_id and s["id"] != spool_id for s in self.spools.values()):
            raise DuplicateSpoolTagError

    @staticmethod
    def matches(spool: dict[str, Any], query: str) -> bool:
        return any(query in str(spool[column]).lower() for column in ("brand", "material", "color"))

    @staticmethod
    def in_listing_order(spools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(spools, key=lambda spool: (-spool["active"], -spool["created_at"], -spool["id"]))
