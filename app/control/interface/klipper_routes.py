from fastapi import APIRouter, Response

from app.control.interface.dependencies import Console
from app.control.interface.error_mapping import control_errors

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


@router.get("/logs/{name}")
async def download_log(name: str, printer_console: Console) -> Response:
    with control_errors():
        content = await printer_console.download_log(name)
    headers = {"Content-Disposition": f'attachment; filename="{name}.log"'}
    return Response(content, media_type="text/plain; charset=utf-8", headers=headers)


@router.get("/web_clients")
async def web_clients(printer_console: Console) -> list[dict]:
    """Fluidd or Mainsail, when the printer host has one: they are served on the host's own address."""
    return await printer_console.web_clients()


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
async def start_print(filename: str, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.start_print(filename)
