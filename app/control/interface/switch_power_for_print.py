"""The power step before a print, done by the power context with the printer's switch."""

from collections.abc import Callable

import httpx

from app.bootstrap.settings import Settings
from app.ports import EnergyReadingsPort
from app.power.composition import power_on_for_print
from app.power.contracts import PrinterPower


class SwitchPowerForPrint:
    def __init__(
        self,
        create_client: Callable[..., httpx.AsyncClient],
        home_assistant: EnergyReadingsPort,
        printer_power: PrinterPower,
        app_settings: Settings,
    ) -> None:
        self.create_client = create_client
        self.home_assistant = home_assistant
        self.printer_power = printer_power
        self.app_settings = app_settings

    async def power_on_for_print(self) -> None:
        await power_on_for_print(self.create_client, self.home_assistant, self.printer_power, self.app_settings)
