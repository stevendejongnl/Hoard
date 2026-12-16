from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from app.health.interface.dependencies import Overview

router = APIRouter(prefix="/api/system", tags=["system"])


class HiddenRows(BaseModel):
    keys: list[str]


@router.get("")
async def get_system(overview: Overview) -> dict[str, Any]:
    return await overview.read_overview()


@router.put("/hidden")
async def set_hidden_rows(hidden_rows: HiddenRows, overview: Overview) -> dict[str, list[str]]:
    await overview.set_hidden_rows(hidden_rows.keys)
    return {"hidden": await overview.list_hidden_rows()}
