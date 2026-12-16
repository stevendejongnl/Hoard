from fastapi import APIRouter, Depends

from app.control.interface.dependencies import Console
from app.control.interface.error_mapping import control_errors
from app.control.interface.request_models import (
    BabystepRequest,
    ExtrudeRequest,
    FanRequest,
    FlowRequest,
    GcodeRequest,
    HomeRequest,
    MacroRequest,
    MoveRequest,
    ProbeRequest,
    SpeedRequest,
    TemperatureRequest,
)

router = APIRouter(prefix="/api/control", tags=["control"])


async def require_idle_printer(printer_console: Console) -> None:
    with control_errors():
        await printer_console.require_idle()


Idle = Depends(require_idle_printer)


@router.get("/lock")
async def lock_state(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.lock_state()


@router.get("/status")
async def status(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.status()


@router.post("/move", dependencies=[Idle])
async def move(request: MoveRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/home", dependencies=[Idle])
async def home(request: HomeRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/extrude", dependencies=[Idle])
async def extrude(request: ExtrudeRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/temperature")
async def temperature(request: TemperatureRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/speed")
async def speed(request: SpeedRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/flow")
async def flow(request: FlowRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/fan")
async def fan(request: FanRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/babystep")
async def babystep(request: BabystepRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/macro", dependencies=[Idle])
async def macro(request: MacroRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/gcode", dependencies=[Idle])
async def gcode(request: GcodeRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script)


@router.post("/probe", dependencies=[Idle])
async def probe(request: ProbeRequest, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_script(request.script())


@router.post("/calibrate/{step}", dependencies=[Idle])
async def calibrate(step: str, printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.run_calibration(step)


@router.get("/config/pending")
async def pending_config_changes(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.pending_changes()


@router.get("/probe_offset")
async def probe_offset(printer_console: Console) -> dict:
    """The z_offset of the probe in the printer's config, not the temporary offset of a babystep."""
    with control_errors():
        return await printer_console.probe_offset()


@router.post("/config/save", dependencies=[Idle])
async def save_config(printer_console: Console) -> dict:
    """Writes the pending changes to the printer's config. Klipper restarts, and Hoard expects that."""
    with control_errors():
        return await printer_console.save_config()


@router.get("/macros")
async def macros(printer_console: Console) -> list[dict]:
    with control_errors():
        return await printer_console.macros()


@router.get("/console")
async def console(printer_console: Console) -> list[dict]:
    with control_errors():
        return await printer_console.console_lines()


@router.get("/bed_mesh")
async def bed_mesh(printer_console: Console) -> dict:
    with control_errors():
        return await printer_console.bed_mesh()
