"""The providers of the control routes. A test replaces one in `app.dependency_overrides` with a fake."""

from typing import Annotated

from fastapi import Depends, Request

from app.control.application.ports import ControlLayoutRepository, PowerForPrint, TemperatureReadings
from app.control.application.printer_console import PrinterConsole
from app.control.interface.moonraker_printer_line import MoonrakerPrinterLine
from app.control.interface.moonraker_temperature_readings import MoonrakerTemperatureReadings
from app.control.interface.switch_power_for_print import SwitchPowerForPrint
from app.platform.moonraker.client import MoonrakerClient
from app.power.contracts import PrinterPower
from app.routes.dependencies import (
    AppSettings,
    HomeAssistant,
    HttpClientFactory,
    provide_moonraker,
    provide_printer_power,
)


def provide_control_layouts(request: Request) -> ControlLayoutRepository:
    return request.app.state.control_layouts


ControlLayouts = Annotated[ControlLayoutRepository, Depends(provide_control_layouts)]


def provide_temperature_readings(
    moonraker: Annotated[MoonrakerClient, Depends(provide_moonraker)],
) -> TemperatureReadings:
    return MoonrakerTemperatureReadings(moonraker)


Temperatures = Annotated[TemperatureReadings, Depends(provide_temperature_readings)]


def provide_power_for_print(
    create_client: HttpClientFactory,
    home_assistant: HomeAssistant,
    printer_power: Annotated[PrinterPower, Depends(provide_printer_power)],
    app_settings: AppSettings,
) -> PowerForPrint:
    return SwitchPowerForPrint(create_client, home_assistant, printer_power, app_settings)


def provide_printer_console(
    moonraker: Annotated[MoonrakerClient, Depends(provide_moonraker)],
    printer_power: Annotated[PrinterPower, Depends(provide_printer_power)],
    power_for_print: Annotated[PowerForPrint, Depends(provide_power_for_print)],
) -> PrinterConsole:
    return PrinterConsole(MoonrakerPrinterLine(moonraker), printer_power, power_for_print)


Console = Annotated[PrinterConsole, Depends(provide_printer_console)]
