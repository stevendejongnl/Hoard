"""The use cases of the spools: list, find by tag, create, update and delete."""

from collections.abc import Mapping
from typing import Any

from app.shared.application.ports import BackgroundSpawner, Cache
from app.spools.application.ports import PRINT_HISTORY_PREFIX, SPOOL_LIST_KEY, PriceRecalculator, SpoolRepository
from app.spools.domain.changes import collect_spool_changes
from app.spools.domain.errors import SpoolInUseError, SpoolNotFoundError, SpoolTagNotFoundError

SPOOL_LIST_SECONDS = 1800


class SpoolService:
    def __init__(
        self,
        repository: SpoolRepository,
        cache: Cache,
        recalculate_prices: PriceRecalculator,
        spawn: BackgroundSpawner,
    ) -> None:
        self.repository = repository
        self.cache = cache
        self.recalculate_prices = recalculate_prices
        self.spawn = spawn

    async def list_spools(self) -> list[dict[str, Any]]:
        return await self.cache.get_or_set(SPOOL_LIST_KEY, self.repository.list_spools, SPOOL_LIST_SECONDS)

    async def find_spool_by_tag(self, tag_id: str) -> dict[str, Any]:
        spool = await self.repository.find_spool_by_tag(tag_id)
        if not spool:
            raise SpoolTagNotFoundError
        return spool

    async def create_spool(self, fields: Mapping[str, Any]) -> dict[str, Any]:
        spool = await self.repository.create_spool(dict(fields))
        await self.cache.invalidate(SPOOL_LIST_KEY)
        return spool

    async def update_spool(self, spool_id: int, fields: Mapping[str, Any]) -> dict[str, Any]:
        changes = collect_spool_changes(fields)
        spool = await self.repository.update_spool(spool_id, changes)
        if not spool:
            raise SpoolNotFoundError
        if "cost_per_gram" in changes:
            self.spawn("spool price recalculation", self.recalculate_prices(spool_id))
        await self.forget_cached_spools()
        return spool

    async def delete_spool(self, spool_id: int) -> None:
        if not await self.repository.delete_spool(spool_id):
            raise SpoolInUseError
        await self.forget_cached_spools()

    async def forget_cached_spools(self) -> None:
        await self.cache.invalidate(SPOOL_LIST_KEY)
        await self.cache.invalidate_prefix(PRINT_HISTORY_PREFIX)
