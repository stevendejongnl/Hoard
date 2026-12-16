from fastapi import APIRouter, Query

from app.control.application.temperature_history import read_temperature_history
from app.control.interface.dependencies import Temperatures
from app.control.interface.error_mapping import control_errors

router = APIRouter(prefix="/api/temperatures", tags=["temperatures"])

DEFAULT_WINDOW_SECONDS = 600
DEFAULT_INTERVAL_SECONDS = 5


@router.get("/history")
async def list_temperature_history(
    readings: Temperatures,
    seconds: int = Query(DEFAULT_WINDOW_SECONDS, gt=0),
    interval: int = Query(DEFAULT_INTERVAL_SECONDS, gt=0),
) -> dict:
    with control_errors():
        return await read_temperature_history(readings, seconds, interval)
