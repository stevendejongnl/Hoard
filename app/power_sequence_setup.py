"""Builds the power sequence from the settings of the app: the switches in Home Assistant and the printer's host."""

from collections.abc import Callable
from typing import Any

import httpx

from app import home_assistant
from app.config import settings
from app.power_sequence import PowerSequence
from app.server_sent_events import hub
from app.switches import SwitchDefinition, configured_switches

HA_TIMEOUT_SECONDS = 10


class HomeAssistantSwitches:
    def __init__(
        self,
        reader: Any = home_assistant,
        http_client_factory: Callable[..., httpx.AsyncClient] = httpx.AsyncClient,
        app_settings: Any = settings,
    ) -> None:
        self._reader = reader
        self._http_client_factory = http_client_factory
        self._settings = app_settings

    async def state(self, definition: SwitchDefinition) -> str:
        try:
            return (await self._reader.get_state(definition.entity_id))["state"]
        except Exception:
            return "unknown"

    async def turn_on(self, definition: SwitchDefinition) -> None:
        await self._call("turn_on", definition)

    async def turn_off(self, definition: SwitchDefinition) -> None:
        await self._call("turn_off", definition)

    async def _call(self, service: str, definition: SwitchDefinition) -> None:
        async with self._http_client_factory() as client:
            response = await client.post(
                f"{self._settings.ha_url}/api/services/homeassistant/{service}",
                headers={"Authorization": f"Bearer {self._settings.ha_token}"},
                json={"entity_id": definition.entity_id},
                timeout=HA_TIMEOUT_SECONDS,
            )
            response.raise_for_status()


def build_power_sequence(klipper: Any, power: Any, reader: Any = home_assistant, event_hub: Any = hub) -> PowerSequence:
    return PowerSequence(
        configured_switches,
        switches=HomeAssistantSwitches(reader),
        klipper=klipper,
        printer_power=power,
        read_print_state=lambda: event_hub.last_value("printer_state").get("state", "standby"),
    )
