"""The one file of the control context that sees all its layers: the rest of the app imports this file and the contracts.

The app includes the routers of the context, builds the control access from the event hub and hands the printer
gateway to the routes of other contexts that talk to the printer.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from app.control.application.control_access import ControlAccess
from app.control.infrastructure.in_memory_control_layouts import InMemoryControlLayoutRepository
from app.control.infrastructure.schema import create_control_schema
from app.control.infrastructure.sqlite_control_layouts import SqliteControlLayoutRepository
from app.control.interface.access_routes import router as access_router
from app.control.interface.klipper_routes import router as klipper_router
from app.control.interface.layout_routes import router as layout_router
from app.control.interface.moonraker_printer_line import MoonrakerPrinterLine
from app.control.interface.printer_failure import explain_failure
from app.control.interface.printer_gateway import ask_printer, command_printer
from app.control.interface.printer_routes import router as printer_router
from app.control.interface.temperature_routes import router as temperature_router

routers = (access_router, layout_router, printer_router, klipper_router)


def build_control_access(announce: Callable[[dict[str, Any]], Awaitable[None]]) -> ControlAccess:
    return ControlAccess(announce=announce)


__all__ = [
    "MoonrakerPrinterLine",
    "InMemoryControlLayoutRepository",
    "SqliteControlLayoutRepository",
    "create_control_schema",
    "ask_printer",
    "build_control_access",
    "command_printer",
    "explain_failure",
    "routers",
    "temperature_router",
]
