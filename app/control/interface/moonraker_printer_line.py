"""The line to the printer over Moonraker: a failure becomes the error that explains it to the person who asked."""

from typing import Any

from app.control.domain.errors import PrinterFailedError
from app.control.interface.printer_failure import describe_failure
from app.moonraker import MoonrakerClient


class MoonrakerPrinterLine:
    def __init__(self, moonraker: MoonrakerClient) -> None:
        self.moonraker = moonraker

    async def ask(self, path: str, **params: Any) -> Any:
        try:
            return await self.moonraker.get(path, **params)
        except Exception as failure:
            raise await self.explain(failure) from failure

    async def try_ask(self, path: str, **params: Any) -> Any | None:
        try:
            return await self.moonraker.get(path, **params)
        except Exception:
            return None

    async def command(self, path: str, **data: Any) -> None:
        try:
            await self.moonraker.post(path, **data)
        except Exception as failure:
            raise await self.explain(failure) from failure

    async def explain(self, failure: Exception) -> PrinterFailedError:
        status_code, text = await describe_failure(self.moonraker, failure)
        return PrinterFailedError(status_code, text)
