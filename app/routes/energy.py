"""How much energy the printer used today and in the running print, and what that cost."""

import logging
from datetime import datetime, timedelta

from fastapi import APIRouter
from pydantic import AwareDatetime

from app.power.domain.auto_power_off import BUSY_PRINT_STATES
from app.routes.dependencies import HomeAssistant, Moonraker, Now

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/control/energy", tags=["control"])

_NO_PRICE = 0.001


async def _price_between(home_assistant: HomeAssistant, start: datetime, end: datetime) -> float:
    price = await home_assistant.avg_price_over(start, end)
    return price if price >= _NO_PRICE else await home_assistant.avg_price_hours()


async def _energy_between(home_assistant: HomeAssistant, start: datetime, end: datetime) -> dict | None:
    try:
        kwh = await home_assistant.energy_used_kwh(start, end)
        if kwh is None:
            return None
        price = await _price_between(home_assistant, start, end)
    except Exception:
        log.warning("The energy between %s and %s could not be read", start, end, exc_info=True)
        return None
    return {"kwh": round(kwh, 2), "eur": round(kwh * price, 2)}


async def _running_print_start(moonraker: Moonraker, now: datetime) -> datetime | None:
    try:
        status = await moonraker.get("/printer/objects/query", print_stats="")
        print_stats = status["status"]["print_stats"]
        if print_stats["state"] not in BUSY_PRINT_STATES:
            return None
        return now - timedelta(seconds=print_stats["total_duration"])
    except Exception:
        log.warning("The start of the running print could not be read", exc_info=True)
        return None


@router.get("")
async def get_energy(since: AwareDatetime, home_assistant: HomeAssistant, moonraker: Moonraker, now: Now) -> dict:
    """The energy used since `since` (the start of today) and by the running print, in kWh and euros."""
    print_start = await _running_print_start(moonraker, now)
    return {
        "today": await _energy_between(home_assistant, since, now),
        "print": await _energy_between(home_assistant, print_start, now) if print_start else None,
    }
