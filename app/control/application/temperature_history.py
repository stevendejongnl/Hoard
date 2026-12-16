"""The use case of the temperature chart: the samples of the last while."""

from app.control.application.ports import TemperatureReadings
from app.control.domain.temperature_history import describe_temperature_history


async def read_temperature_history(readings: TemperatureReadings, window_seconds: int, interval_seconds: int) -> dict:
    store = await readings.read_store()
    return describe_temperature_history(store, window_seconds, interval_seconds)
