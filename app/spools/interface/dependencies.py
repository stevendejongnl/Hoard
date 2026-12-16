"""The providers of the spool routes. A test replaces one in `app.dependency_overrides` with a fake."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request

from app.background_tasks import run_in_background
from app.routes.dependencies import provide_cache, provide_spool_repository
from app.shared.application.ports import Cache
from app.spools.application.ports import SpoolRepository
from app.spools.application.service import SpoolService


def provide_spool_price_recalculator(request: Request) -> Callable[[int], Coroutine[Any, Any, None]]:
    return request.app.state.history_reconciler.recalculate_spool_prints


def provide_spool_service(
    repository: Annotated[SpoolRepository, Depends(provide_spool_repository)],
    cache: Annotated[Cache, Depends(provide_cache)],
    recalculate_prices: Annotated[
        Callable[[int], Coroutine[Any, Any, None]], Depends(provide_spool_price_recalculator)
    ],
) -> SpoolService:
    return SpoolService(repository, cache, recalculate_prices, run_in_background)


Spools = Annotated[SpoolService, Depends(provide_spool_service)]
