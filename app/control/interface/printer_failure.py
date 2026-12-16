import httpx
from fastapi import HTTPException

from app.control.interface.printer_errors import explain_printer_error
from app.platform.moonraker.client import MoonrakerClient


async def read_klipper_state(moonraker: MoonrakerClient) -> dict | None:
    """What Klipper says about itself, or None when that cannot be read."""
    try:
        info = await moonraker.get("/printer/info")
        return {"state": info["state"], "message": info.get("state_message", "")}
    except Exception:
        return None


async def describe_failure(moonraker: MoonrakerClient, failure: Exception) -> tuple[int, str]:
    """The status code and the text for a failed request to the printer. Klipper is asked only when the printer refused."""
    klipper = await read_klipper_state(moonraker) if isinstance(failure, httpx.HTTPStatusError) else None
    return explain_printer_error(failure, klipper)


async def explain_failure(moonraker: MoonrakerClient, failure: Exception) -> HTTPException:
    """The error to raise for a failed request to the printer."""
    status_code, text = await describe_failure(moonraker, failure)
    return HTTPException(status_code, text)
