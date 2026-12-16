from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.health.composition import build_system_overview
from app.health.contracts import HiddenRowsRepository, SystemFaultRepository, SystemOverview
from app.routes.dependencies import Moonraker, provide_hidden_rows_repository, provide_system_fault_repository

router = APIRouter(prefix="/api/system", tags=["system"])


class HiddenRows(BaseModel):
    keys: list[str]


def provide_system_overview(
    moonraker: Moonraker,
    fault_history: Annotated[SystemFaultRepository, Depends(provide_system_fault_repository)],
    hidden_rows: Annotated[HiddenRowsRepository, Depends(provide_hidden_rows_repository)],
) -> SystemOverview:
    return build_system_overview(moonraker, fault_history, hidden_rows)


Overview = Annotated[SystemOverview, Depends(provide_system_overview)]


@router.get("")
async def get_system(overview: Overview) -> dict[str, Any]:
    return await overview.read_overview()


@router.put("/hidden")
async def set_hidden_rows(hidden_rows: HiddenRows, overview: Overview) -> dict[str, list[str]]:
    await overview.set_hidden_rows(hidden_rows.keys)
    return {"hidden": await overview.list_hidden_rows()}
