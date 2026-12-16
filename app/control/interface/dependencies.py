"""The providers of the control routes. A test replaces one in `app.dependency_overrides` with a fake."""

from typing import Annotated

from fastapi import Depends, Request

from app.control.application.ports import ControlLayoutRepository
from app.control.application.printer_console import PrinterConsole
from app.control.interface.moonraker_printer_line import MoonrakerPrinterLine
from app.moonraker import MoonrakerClient
from app.power.contracts import PrinterPower
from app.routes.dependencies import provide_moonraker, provide_printer_power


def provide_control_layouts(request: Request) -> ControlLayoutRepository:
    return request.app.state.control_layouts


ControlLayouts = Annotated[ControlLayoutRepository, Depends(provide_control_layouts)]


def provide_printer_console(
    moonraker: Annotated[MoonrakerClient, Depends(provide_moonraker)],
    printer_power: Annotated[PrinterPower, Depends(provide_printer_power)],
) -> PrinterConsole:
    return PrinterConsole(MoonrakerPrinterLine(moonraker), printer_power)


Console = Annotated[PrinterConsole, Depends(provide_printer_console)]
