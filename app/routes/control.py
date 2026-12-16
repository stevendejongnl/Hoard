from collections.abc import Callable
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Response

from app.moonraker import MoonrakerClient
from app.power.composition import power_on_for_print
from app.routes.dependencies import AppSettings, HomeAssistant, HttpClientFactory, Moonraker, PrinterPowerControl
from app.routes.printer_failure import explain_failure
from app.routes.printer_gateway import command_printer

router = APIRouter(prefix="/api/control", tags=["control"])

CreateClient = Callable[..., httpx.AsyncClient]


async def _command_printer(moonraker: MoonrakerClient, path: str, answer: dict | None = None, **data: str) -> dict:
    """Post a command to Moonraker; a printer that refuses is a 502."""
    await command_printer(moonraker, path, **data)
    return answer if answer is not None else {"ok": True}


async def _restart_printer(moonraker: MoonrakerClient, printer_power: PrinterPowerControl, path: str) -> dict:
    """A restart that went through makes the loss of Klipper expected for a while."""
    answer = await _command_printer(moonraker, path)
    printer_power.note_expected_restart()
    return answer


@router.post("/restart")
async def restart_klipper(moonraker: Moonraker, printer_power: PrinterPowerControl) -> dict:
    return await _restart_printer(moonraker, printer_power, "/printer/restart")


@router.get("/klipper")
async def klipper_state(moonraker: Moonraker) -> dict:
    """What Klipper says about itself; when Klipper does not answer, what Moonraker says about Klipper."""
    try:
        info = await moonraker.get("/printer/info")
        return {"state": info["state"], "message": info.get("state_message", "")}
    except Exception:
        pass
    try:
        return {"state": (await moonraker.get("/server/info"))["klippy_state"], "message": ""}
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc


LOG_NAMES = ("klippy", "moonraker")


@router.get("/logs/{name}")
async def download_log(name: str, moonraker: Moonraker) -> Response:
    if name not in LOG_NAMES:
        raise HTTPException(404, "Log not found")
    try:
        content = await moonraker.download_log(name)
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc
    headers = {"Content-Disposition": f'attachment; filename="{name}.log"'}
    return Response(content, media_type="text/plain; charset=utf-8", headers=headers)


WEB_CLIENTS = {"fluidd": "Fluidd", "mainsail": "Mainsail"}


def find_installed_clients(config: dict) -> list[str]:
    sections = [name.lower() for name in config if name.startswith("update_manager")]
    return [label for key, label in WEB_CLIENTS.items() if any(key in section for section in sections)]


@router.get("/web_clients")
async def web_clients(moonraker: Moonraker) -> list[dict]:
    """Fluidd or Mainsail, when the printer host has one: they are served on the host's own address."""
    try:
        config = (await moonraker.get("/server/config"))["config"]
    except Exception:
        return []
    parts = urlsplit(moonraker.base_url)
    return [{"name": name, "url": f"{parts.scheme}://{parts.hostname}"} for name in find_installed_clients(config)]


@router.post("/firmware_restart")
async def firmware_restart(moonraker: Moonraker, printer_power: PrinterPowerControl) -> dict:
    return await _restart_printer(moonraker, printer_power, "/printer/firmware_restart")


@router.post("/emergency_stop")
async def emergency_stop(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/emergency_stop")


@router.post("/pause")
async def pause_print(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/print/pause")


@router.post("/resume")
async def resume_print(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/print/resume")


@router.post("/cancel")
async def cancel_print(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/print/cancel")


@router.post("/print")
async def start_print(
    filename: str,
    moonraker: Moonraker,
    create_client: HttpClientFactory,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: AppSettings,
) -> dict:
    await power_on_for_print(create_client, home_assistant, printer_power, app_settings)
    return await _command_printer(
        moonraker, "/printer/print/start", {"ok": True, "filename": filename}, filename=filename
    )
