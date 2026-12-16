"""Reads the printer's host through Moonraker."""

from typing import Any

import httpx

from app.platform.moonraker.circuit_breaker import PrinterUnreachableError

READ_FAILURES = (httpx.HTTPError, PrinterUnreachableError)


class MoonrakerHostReadings:
    def __init__(self, moonraker: Any) -> None:
        self.moonraker = moonraker

    async def read(self, path: str, **params: str) -> dict[str, Any] | None:
        try:
            return await self.moonraker.get(path, **params)
        except READ_FAILURES:
            return None
