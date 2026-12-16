"""Switches the printer's power off when it has been idle for a set time."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.power.domain.auto_power_off import (
    HEATERS,
    AutoPowerOffSettings,
    AutoPowerOffStatus,
    PrinterActivity,
    is_busy,
)
from app.shared.application.ports import Clock, Sleep

log = logging.getLogger(__name__)

CHECK_SECONDS = 30.0


class AutoPowerOff:
    def __init__(
        self,
        read_activity: Callable[[], Awaitable[PrinterActivity]],
        load_settings: Callable[[], Awaitable[AutoPowerOffSettings]],
        power_off: Callable[[], Awaitable[None]],
        clock: Clock = time.time,
    ) -> None:
        self._read_activity = read_activity
        self._load_settings = load_settings
        self._power_off = power_off
        self._clock = clock
        self._idle_since: float | None = None
        self._postponed_until = 0.0
        self._canceled = False
        self._off_at: float | None = None
        self._enabled = True

    async def check(self) -> None:
        activity, settings = await self._read_activity(), await self._load_settings()
        self._enabled = settings.enabled
        if is_busy(activity):
            self._canceled = False
        if not self._is_waiting(activity, settings):
            self._idle_since, self._off_at = None, None
            return
        now = self._clock()
        if self._idle_since is None:
            self._idle_since = now
        self._off_at = max(self._idle_since + settings.idle_minutes * 60, self._postponed_until)
        if now >= self._off_at:
            await self._power_off()
            self._idle_since, self._off_at = None, None

    def _is_waiting(self, activity: PrinterActivity, settings: AutoPowerOffSettings) -> bool:
        return (
            settings.enabled
            and activity.switch_on
            and activity.heaters_known
            and not is_busy(activity)
            and not self._canceled
        )

    def postpone(self, seconds: float) -> None:
        self._postponed_until = self._clock() + seconds
        self._canceled = False

    def cancel(self) -> None:
        self._canceled = True
        self._off_at = None

    def status(self) -> AutoPowerOffStatus:
        return AutoPowerOffStatus(enabled=self._enabled, off_at=self._off_at)


async def read_printer_activity(
    klipper: Any,
    read_printer_state: Callable[[], dict[str, Any]],
    read_power: Callable[[], dict[str, Any]],
) -> PrinterActivity:
    """What the printer is doing now. A printer that does not answer has unknown heaters, which holds the idle timer."""
    try:
        status = (await klipper.get("/printer/objects/query", extruder="", heater_bed="")).get("status", {})
        temperatures = [status[heater]["temperature"] for heater in HEATERS if "temperature" in status.get(heater, {})]
        heaters_known = True
    except Exception:
        temperatures, heaters_known = [], False
    return PrinterActivity(
        print_state=read_printer_state().get("state", "standby"),
        heater_temperatures=temperatures,
        switch_on=read_power().get("switch") == "on",
        heaters_known=heaters_known,
    )


async def watch_auto_power_off(
    auto_power_off: Any,
    sleep: Sleep = asyncio.sleep,
    interval: float = CHECK_SECONDS,
) -> None:
    """Runs all the time, so a printer that has been idle long enough is switched off."""
    while True:
        try:
            await auto_power_off.check()
        except Exception as exc:
            log.warning("Auto power-off error: %s", exc)
        await sleep(interval)
