"""The one adapter to the switches in Home Assistant: read a state, turn a switch on or off."""

from collections.abc import Callable
from typing import Any

import httpx

from app.power.domain.switches import SwitchDefinition

HA_TIMEOUT_SECONDS = 10


class HomeAssistantSwitches:
    def __init__(
        self,
        reader: Any,
        app_settings: Any,
        http_client_factory: Callable[..., httpx.AsyncClient] = httpx.AsyncClient,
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
