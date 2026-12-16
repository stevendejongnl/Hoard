"""The temperature store of Moonraker: a failure is a bad gateway with the text of the failure, without Klipper."""

from app.control.domain.errors import PrinterFailedError
from app.platform.moonraker.client import MoonrakerClient


class MoonrakerTemperatureReadings:
    def __init__(self, moonraker: MoonrakerClient) -> None:
        self.moonraker = moonraker

    async def read_store(self) -> dict:
        try:
            return await self.moonraker.get("/server/temperature_store")
        except Exception as failure:
            raise PrinterFailedError(502, str(failure)) from failure
