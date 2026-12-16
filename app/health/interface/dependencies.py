"""The providers of the system routes. A test replaces one in `app.dependency_overrides` with a fake."""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Request

from app.health.application.ports import HiddenRowsRepository, SystemFaultHistory, SystemFaultRepository
from app.health.application.system_overview import SystemOverview
from app.routes.dependencies import Moonraker

SystemOverviewFactory = Callable[[Any, SystemFaultHistory, HiddenRowsRepository], SystemOverview]


def provide_system_fault_repository(request: Request) -> SystemFaultRepository:
    return request.app.state.system_fault_repository


def provide_hidden_rows_repository(request: Request) -> HiddenRowsRepository:
    return request.app.state.hidden_rows_repository


def provide_system_overview_factory(request: Request) -> SystemOverviewFactory:
    return request.app.state.system_overview_factory


def provide_system_overview(
    moonraker: Moonraker,
    build_overview: Annotated[SystemOverviewFactory, Depends(provide_system_overview_factory)],
    fault_history: Annotated[SystemFaultRepository, Depends(provide_system_fault_repository)],
    hidden_rows: Annotated[HiddenRowsRepository, Depends(provide_hidden_rows_repository)],
) -> SystemOverview:
    return build_overview(moonraker, fault_history, hidden_rows)


Overview = Annotated[SystemOverview, Depends(provide_system_overview)]
