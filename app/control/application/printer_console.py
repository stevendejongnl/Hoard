"""The use cases of the Control page: read the printer, send it a script, restart it, save its config, start a print."""

from typing import Any

from app.control.application.ports import PowerForPrint, PrinterLine, RestartNotes
from app.control.domain.commands import CALIBRATION_STEPS, is_locked
from app.control.domain.config_save import CONFIGFILE_ATTRIBUTES, SAVE_CONFIG_SCRIPT, describe_pending_changes
from app.control.domain.errors import (
    CalibrationStepNotFoundError,
    LogNotFoundError,
    NothingToSaveError,
    PrinterLockedError,
    PrinterObjectMissingError,
)
from app.control.domain.logs import LOG_NAMES
from app.control.domain.macros import FLUIDD_MACROS_KEY, FLUIDD_NAMESPACE, describe_macros
from app.control.domain.probe_offset import find_probe_offset
from app.control.domain.status import describe_klipper_info, describe_status, list_fan_objects
from app.control.domain.web_clients import describe_web_clients

OBJECTS_QUERY = "/printer/objects/query"
OBJECTS_LIST = "/printer/objects/list"
GCODE_SCRIPT = "/printer/gcode/script"
GCODE_STORE = "/server/gcode_store"
STATUS_OBJECTS = ("print_stats", "toolhead", "extruder", "heater_bed", "fan", "gcode_move", "manual_probe")
CONSOLE_LINES = 300


class PrinterConsole:
    def __init__(self, printer: PrinterLine, restarts: RestartNotes, power: PowerForPrint) -> None:
        self.printer = printer
        self.restarts = restarts
        self.power = power

    async def read_print_state(self) -> str:
        """The printer's print state; a printer that cannot say is a failed request, so nothing moves on a guess."""
        answer = await self.printer.ask(OBJECTS_QUERY, print_stats="")
        try:
            return answer["status"]["print_stats"]["state"]
        except KeyError as missing:
            raise PrinterObjectMissingError(missing.args[0]) from missing

    async def lock_state(self) -> dict:
        state = await self.read_print_state()
        return {"locked": is_locked(state), "state": state}

    async def require_idle(self) -> None:
        if is_locked(await self.read_print_state()):
            raise PrinterLockedError

    async def run_script(self, script: str) -> dict:
        await self.printer.command(GCODE_SCRIPT, script=script)
        return {"ok": True}

    async def run_calibration(self, step: str) -> dict:
        if step not in CALIBRATION_STEPS:
            raise CalibrationStepNotFoundError(step)
        return await self.run_script(CALIBRATION_STEPS[step])

    async def command(self, path: str, answer: dict | None = None, **data: str) -> dict:
        """Post a command to the printer; the answer is `ok` unless the caller gives one."""
        await self.printer.command(path, **data)
        return answer if answer is not None else {"ok": True}

    async def restart(self, path: str) -> dict:
        """A restart that went through makes the loss of Klipper expected for a while."""
        answer = await self.command(path)
        self.restarts.note_expected_restart()
        return answer

    async def start_print(self, filename: str) -> dict:
        """The power comes on first, so a printer that is off can take the print."""
        await self.power.power_on_for_print()
        answer = {"ok": True, "filename": filename}
        return await self.command("/printer/print/start", answer, filename=filename)

    async def download_log(self, name: str) -> bytes:
        if name not in LOG_NAMES:
            raise LogNotFoundError(name)
        return await self.printer.download_log(name)

    async def web_clients(self) -> list[dict]:
        """A printer host that does not say what it runs gets no links, not an error."""
        answer = await self.printer.try_ask("/server/config")
        try:
            config = (answer or {})["config"]
        except Exception:
            return []
        return describe_web_clients(config, self.printer.address)

    async def klipper_state(self) -> dict:
        """What Klipper says about itself; when Klipper does not answer, what Moonraker says about Klipper."""
        described = describe_klipper_info(await self.printer.try_ask("/printer/info"))
        if described:
            return described
        server = await self.printer.ask("/server/info")
        try:
            return {"state": server["klippy_state"], "message": ""}
        except Exception as failure:
            raise await self.printer.explain(failure) from failure

    async def read_fan_objects(self) -> list[str]:
        listing = await self.printer.ask(OBJECTS_LIST)
        try:
            return list_fan_objects(listing["objects"])
        except Exception as failure:
            raise await self.printer.explain(failure) from failure

    async def status(self) -> dict:
        fan_objects = await self.read_fan_objects()
        answer = await self.printer.ask(OBJECTS_QUERY, **dict.fromkeys([*STATUS_OBJECTS, *fan_objects], ""))
        try:
            return describe_status(answer["status"], fan_objects)
        except KeyError as missing:
            raise PrinterObjectMissingError(missing.args[0]) from missing

    async def read_config_file(self) -> dict:
        answer = await self.printer.ask(OBJECTS_QUERY, configfile=CONFIGFILE_ATTRIBUTES)
        return answer["status"]["configfile"]

    async def pending_changes(self) -> dict:
        return describe_pending_changes(await self.read_config_file())

    async def probe_offset(self) -> dict:
        """The z_offset of the probe in the printer's config, not the temporary offset of a babystep."""
        return find_probe_offset((await self.read_config_file()).get("settings", {}))

    async def save_config(self) -> dict:
        """Writes the pending changes to the printer's config. Klipper restarts, and Hoard expects that."""
        if not (await self.pending_changes())["pending"]:
            raise NothingToSaveError
        answer = await self.run_script(SAVE_CONFIG_SCRIPT)
        self.restarts.note_expected_restart()
        return answer

    async def read_decoration(self, path: str, **params: str) -> dict:
        """What the printer says about something that only decorates a list: nothing, when it cannot say."""
        return await self.printer.try_ask(path, **params) or {}

    async def macros(self) -> list[dict]:
        answer = await self.printer.ask(OBJECTS_LIST)
        config = await self.read_decoration(OBJECTS_QUERY, configfile="settings")
        fluidd = await self.read_decoration("/server/database/item", namespace=FLUIDD_NAMESPACE, key=FLUIDD_MACROS_KEY)
        settings = config.get("status", {}).get("configfile", {}).get("settings", {})
        return describe_macros(answer["objects"], settings, fluidd.get("value", {}))

    async def console_lines(self) -> list[dict]:
        answer = await self.printer.ask(GCODE_STORE, count=CONSOLE_LINES)
        return answer["gcode_store"]

    async def bed_mesh(self) -> dict[str, Any]:
        answer = await self.printer.ask(OBJECTS_QUERY, bed_mesh="")
        return answer["status"]["bed_mesh"]
