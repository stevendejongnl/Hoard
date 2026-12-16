from typing import Any

from fastapi import APIRouter, HTTPException

from app.power.application.auto_power_off_settings import AutoPowerOffSettingsService
from app.power.domain.auto_power_off import InvalidAutoPowerOffSettingsError
from app.power.interface.schemas import Postponement, SettingsChange
from app.routes.dependencies import AutoPowerOffControl, AutoPowerOffSettingsControl

router = APIRouter(prefix="/api/control/auto-power-off", tags=["control"])


async def _show(settings_service: AutoPowerOffSettingsService, auto_power_off: AutoPowerOffControl) -> dict[str, Any]:
    settings = await settings_service.show()
    return {
        "enabled": settings.enabled,
        "idle_minutes": settings.idle_minutes,
        "off_at": auto_power_off.status().off_at,
    }


@router.get("")
async def get_auto_power_off(
    settings_service: AutoPowerOffSettingsControl, auto_power_off: AutoPowerOffControl
) -> dict[str, Any]:
    return await _show(settings_service, auto_power_off)


@router.put("")
async def change_auto_power_off(
    change: SettingsChange, settings_service: AutoPowerOffSettingsControl, auto_power_off: AutoPowerOffControl
) -> dict[str, Any]:
    try:
        await settings_service.change(change.model_dump(exclude_none=True))
    except InvalidAutoPowerOffSettingsError as exc:
        raise HTTPException(422, str(exc)) from exc
    return await _show(settings_service, auto_power_off)


@router.post("/postpone")
async def postpone_auto_power_off(postponement: Postponement, auto_power_off: AutoPowerOffControl) -> dict[str, bool]:
    """Keeps the power on for this long, counted from now."""
    auto_power_off.postpone(postponement.minutes * 60)
    return {"ok": True}


@router.post("/cancel")
async def cancel_auto_power_off(auto_power_off: AutoPowerOffControl) -> dict[str, bool]:
    """Keeps the power on until the printer has been busy again."""
    auto_power_off.cancel()
    return {"ok": True}
