from fastapi import APIRouter, HTTPException

from app.control.domain.layout import DEVICES
from app.control.interface.dependencies import ControlLayouts
from app.control.interface.layout_models import ControlLayout

router = APIRouter(prefix="/api/control/layout", tags=["control"])


def require_known_device(device: str) -> str:
    if device not in DEVICES:
        raise HTTPException(404, "Device not found")
    return device


@router.get("/{device}")
async def get_layout(device: str, layouts: ControlLayouts) -> dict | None:
    return await layouts.get_layout(require_known_device(device))


@router.put("/{device}")
async def save_layout(device: str, layout: ControlLayout, layouts: ControlLayouts) -> dict:
    values = layout.model_dump()
    await layouts.save_layout(require_known_device(device), values)
    return values


@router.delete("/{device}")
async def reset_layout(device: str, layouts: ControlLayouts) -> dict:
    await layouts.delete_layout(require_known_device(device))
    return {"ok": True}
