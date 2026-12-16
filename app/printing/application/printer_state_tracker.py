"""Keeps the live printer state: what a status update changes, what is published and when."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.printing.application.ports import Notifier, PrinterEvents
from app.printing.domain.print_progress import blend_progress, file_relative_progress
from app.printing.domain.printer_state import (
    has_printer_fields,
    is_print_ended,
    is_standby_during_print,
    merge_printer_state,
    merge_temperatures,
    print_ended_message,
)
from app.shared.application.ports import Sleep

log = logging.getLogger(__name__)


class PrinterStateTracker:
    """Turns Moonraker status updates into printer state and temperature events on the hub."""

    def __init__(
        self,
        notifier: Notifier,
        event_hub: PrinterEvents,
        sleep: Sleep = asyncio.sleep,
        start_task: Callable[[Any], Any] = asyncio.create_task,
        standby_delay_seconds: float = 8,
        *,
        fetch_file_metadata: Callable[[str], Awaitable[dict[str, Any]]],
    ) -> None:
        self._hub = event_hub
        self._notifier = notifier
        self._sleep = sleep
        self._start_task = start_task
        self._standby_delay_seconds = standby_delay_seconds
        self._fetch_file_metadata = fetch_file_metadata
        self._standby_task: Any = None
        self._slicer_progress = 0.0
        self._whole_file_progress = 0.0
        self._file_position: int | None = None
        self._gcode_start_byte: int | None = None
        self._gcode_end_byte: int | None = None
        self._gcode_bytes_filename = ""

    async def handle_status_update(self, params: list[Any]) -> None:
        if not params:
            return
        status = params[0] if isinstance(params[0], dict) else {}

        if has_printer_fields(status):
            previous = self._hub.last_value("printer_state")
            updated = merge_printer_state(previous, status)
            await self._apply_progress(updated, status)
            if is_standby_during_print(previous.get("state"), updated["state"]):
                self._delay_standby(updated)
                return
            await self._publish_printer_state(previous.get("state"), updated)

        await self._publish_temperatures(status)

    async def _apply_progress(self, updated: dict[str, Any], status: dict[str, Any]) -> None:
        """Progress is the average of the slicer's M73 progress and the position in the gcode, as in Fluidd."""
        self._remember_progress_inputs(status)
        await self._load_gcode_bytes(updated["filename"])
        updated["progress"] = self._blended_progress()

    def _remember_progress_inputs(self, status: dict[str, Any]) -> None:
        display_status = status.get("display_status") or {}
        if "progress" in display_status:
            self._slicer_progress = display_status["progress"]
        virtual_sdcard = status.get("virtual_sdcard") or {}
        if "file_position" in virtual_sdcard:
            self._file_position = virtual_sdcard["file_position"]
        if "progress" in virtual_sdcard:
            self._whole_file_progress = virtual_sdcard["progress"]

    async def _load_gcode_bytes(self, filename: str) -> None:
        """Asks once per file where its gcode starts and ends. A failed request is tried again with the next update."""
        if not filename or self._file_position is None or filename == self._gcode_bytes_filename:
            return
        try:
            metadata = await self._fetch_file_metadata(filename)
        except Exception as exc:
            log.warning("File metadata error for %s: %s", filename, exc)
            return
        self._gcode_start_byte = metadata.get("gcode_start_byte")
        self._gcode_end_byte = metadata.get("gcode_end_byte")
        self._gcode_bytes_filename = filename

    def _blended_progress(self) -> float:
        file_progress = file_relative_progress(
            self._file_position, self._whole_file_progress, self._gcode_start_byte, self._gcode_end_byte
        )
        return round(blend_progress(self._slicer_progress, file_progress) * 100, 1)

    def _delay_standby(self, payload: dict[str, Any]) -> None:
        """Hold standby back, so the frontend does not flash "Printer idle" during a normal klippy reconnect."""
        self._cancel_delayed_standby()
        self._standby_task = self._start_task(self._broadcast_after_delay(payload))

    async def _broadcast_after_delay(self, payload: dict[str, Any]) -> None:
        await self._sleep(self._standby_delay_seconds)
        await self._hub.broadcast("printer_state", payload)

    def _cancel_delayed_standby(self) -> None:
        if self._standby_task:
            self._standby_task.cancel()

    async def _publish_printer_state(self, previous_state: Any, updated: dict[str, Any]) -> None:
        self._cancel_delayed_standby()
        self._standby_task = None
        if is_print_ended(previous_state, updated["state"]):
            self._start_task(self._notify_print_ended(updated))
        await self._hub.broadcast("printer_state", updated)

    async def _notify_print_ended(self, updated: dict[str, Any]) -> None:
        title, body = print_ended_message(updated)
        await self._notifier.notify(title, body, "/")

    async def _publish_temperatures(self, status: dict[str, Any]) -> None:
        extruder = status.get("extruder", {})
        bed = status.get("heater_bed", {})
        if not (extruder or bed):
            return
        previous = self._hub.last_value("temps")
        await self._hub.broadcast("temps", merge_temperatures(previous, extruder, bed))
