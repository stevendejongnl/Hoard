"""The settings of the auto power-off: what is shown, and the change that is checked before it is kept."""

from typing import Any

from app.power.application.ports import AutoPowerOffSettingsStore
from app.power.domain.auto_power_off import (
    AutoPowerOffSettings,
    InvalidAutoPowerOffSettingsError,
    build_auto_power_off_settings,
)


class AutoPowerOffSettingsService:
    def __init__(self, store: AutoPowerOffSettingsStore) -> None:
        self.store = store

    async def load(self) -> AutoPowerOffSettings:
        """The stored settings; stored values that make no sense are an error."""
        return build_auto_power_off_settings(await self.store.load_values())

    async def show(self) -> AutoPowerOffSettings:
        """The stored settings, or the defaults when what is stored makes no sense."""
        try:
            return await self.load()
        except InvalidAutoPowerOffSettingsError:
            return AutoPowerOffSettings()

    async def change(self, changes: dict[str, Any]) -> AutoPowerOffSettings:
        """Keeps the change when the result makes sense, and raises InvalidAutoPowerOffSettingsError when not."""
        checked = build_auto_power_off_settings({**await self.store.load_values(), **changes})
        await self.store.save_values(changes)
        return checked
