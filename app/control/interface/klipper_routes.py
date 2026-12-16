from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Response

from app.control.domain.web_clients import find_installed_clients
from app.control.interface.dependencies import Console
from app.control.interface.error_mapping import control_errors
from app.control.interface.printer_failure import explain_failure
from app.power.composition import power_on_for_print
from app.routes.dependencies import AppSettings, HomeAssistant, HttpClientFactory, Moonraker, PrinterPowerControl

router = APIRouter(prefix="/api/control", tags=["control"])


@router.post("/restart")
async def restart_klipper(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.restart("/printer/restart")


@router.get("/klipper")
async def klipper_state(printer_console: Console) -> dict:
    """What Klipper says about itself; when Klipper does not answer, what Moonraker says about Klipper."""
    with control_errors():
        return await printer_console.klipper_state()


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
async def firmware_restart(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.restart("/printer/firmware_restart")


@router.post("/emergency_stop")
async def emergency_stop(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.command("/printer/emergency_stop")


@router.post("/pause")
async def pause_print(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.command("/printer/print/pause")


@router.post("/resume")
async def resume_print(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.command("/printer/print/resume")


@router.post("/cancel")
async def cancel_print(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.command("/printer/print/cancel")


@router.post("/print")
async def start_print(
    filename: str,
    printer_console: Console,
    create_client: HttpClientFactory,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: AppSettings,
) -> dict:
    await power_on_for_print(create_client, home_assistant, printer_power, app_settings)
    with control_errors():
        return await printer_console.command(
            "/printer/print/start", {"ok": True, "filename": filename}, filename=filename
        )
