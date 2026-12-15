"""Hand-written fakes of the ports of the spools context."""

from collections.abc import Awaitable, Callable, Coroutine
from typing import Any

from app.spools.domain.errors import DuplicateSpoolTagError


class FakeSpoolRepository:
    def __init__(self) -> None:
        self.spools: dict[int, dict[str, Any]] = {}
        self.spools_with_prints: set[int] = set()
        self.listed = 0

    async def list_spools(self) -> list[dict[str, Any]]:
        self.listed += 1
        return list(self.spools.values())

    async def find_spool_by_tag(self, tag_id: str) -> dict[str, Any] | None:
        return next((spool for spool in self.spools.values() if spool.get("tag_id") == tag_id), None)

    async def create_spool(self, data: dict[str, Any]) -> dict[str, Any]:
        self.refuse_a_tag_in_use(None, data.get("tag_id"))
        spool = {**data, "id": len(self.spools) + 1}
        self.spools[spool["id"]] = spool
        return spool

    async def update_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        if spool_id not in self.spools:
            return None
        self.refuse_a_tag_in_use(spool_id, data.get("tag_id"))
        self.spools[spool_id] = {**self.spools[spool_id], **data}
        return self.spools[spool_id]

    async def delete_spool(self, spool_id: int) -> bool:
        if spool_id in self.spools_with_prints:
            return False
        self.spools.pop(spool_id, None)
        return True

    def refuse_a_tag_in_use(self, spool_id: int | None, tag_id: str | None) -> None:
        if tag_id and any(s.get("tag_id") == tag_id and s["id"] != spool_id for s in self.spools.values()):
            raise DuplicateSpoolTagError


class FakeSpoolCache:
    def __init__(self) -> None:
        self.stored: dict[str, Any] = {}
        self.invalidated: list[str] = []
        self.invalidated_prefixes: list[str] = []

    async def get_or_set(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: int) -> Any:
        if key not in self.stored:
            self.stored[key] = await fetch()
        return self.stored[key]

    async def invalidate(self, *keys: str) -> None:
        self.invalidated.extend(keys)
        for key in keys:
            self.stored.pop(key, None)

    async def invalidate_prefix(self, prefix: str) -> None:
        self.invalidated_prefixes.append(prefix)


class RecordingSpawner:
    """Keeps the work that the service starts, so a test runs it when it wants to."""

    def __init__(self) -> None:
        self.started: list[tuple[str, Coroutine[Any, Any, Any]]] = []

    def __call__(self, name: str, work: Coroutine[Any, Any, Any]) -> None:
        self.started.append((name, work))

    async def finish_all(self) -> None:
        for _name, work in self.started:
            await work

    @property
    def names(self) -> list[str]:
        return [name for name, _work in self.started]
