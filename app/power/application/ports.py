"""What the power context asks of the world, in its own words."""

from typing import Any, Protocol

from app.power.domain.switches import SwitchDefinition


class AutoPowerOffSettingsStore(Protocol):
    async def load_values(self) -> dict[str, Any]: ...

    async def save_values(self, values: dict[str, Any]) -> None: ...


class SwitchGateway(Protocol):
    """The switches that the printer's power hangs on: read a state, turn one on or off."""

    async def state(self, definition: SwitchDefinition) -> str: ...

    async def turn_on(self, definition: SwitchDefinition) -> None: ...

    async def turn_off(self, definition: SwitchDefinition) -> None: ...
