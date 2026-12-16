"""The one way a route talks to the printer: a failure becomes the error that explains it to the person who asked."""

from typing import Any

from app.control.interface.printer_failure import explain_failure
from app.platform.moonraker.client import MoonrakerClient


async def ask_printer(moonraker: MoonrakerClient, path: str, **params: Any) -> Any:
    """Reads from Moonraker; a printer that cannot answer is an HTTP error with the reason."""
    try:
        return await moonraker.get(path, **params)
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc


async def command_printer(moonraker: MoonrakerClient, path: str, **data: Any) -> None:
    """Posts to Moonraker; a printer that refuses is an HTTP error with the reason."""
    try:
        await moonraker.post(path, **data)
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc
