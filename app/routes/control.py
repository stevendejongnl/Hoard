import asyncio
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Response

from app.config import Settings
from app.home_assistant import get_printer_switch_state
from app.moonraker import MoonrakerClient
from app.power.application.configured_switches import configured_switches, find_printer_switch, find_switch
from app.power.domain.switches import SwitchDefinition, find_dependents
from app.routes.dependencies import AppSettings, HomeAssistant, HttpClientFactory, Moonraker, PrinterPowerControl
from app.routes.printer_failure import explain_failure
from app.routes.printer_gateway import command_printer

router = APIRouter(prefix="/api/control", tags=["control"])

CreateClient = Callable[..., httpx.AsyncClient]


def _ha_headers(app_settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {app_settings.ha_token}"}


async def _ha_service(
    domain: str, service: str, entity_id: str, create_client: CreateClient, app_settings: Settings
) -> None:
    async with create_client() as client:
        response = await client.post(
            f"{app_settings.ha_url}/api/services/{domain}/{service}",
            headers=_ha_headers(app_settings),
            json={"entity_id": entity_id},
            timeout=10,
        )
        response.raise_for_status()


async def read_switch_state(home_assistant: HomeAssistant, entity_id: str) -> str:
    try:
        return (await home_assistant.get_state(entity_id))["state"]
    except Exception:
        return "unknown"


def describe_switch(definition: SwitchDefinition, state: str) -> dict:
    return {
        "key": definition.key,
        "label": definition.label,
        "entity_id": definition.entity_id,
        "state": state,
        "requires": definition.requires,
        "is_printer": definition.is_printer,
        "description": definition.description,
    }


@router.get("/switches")
async def list_switches(home_assistant: HomeAssistant, app_settings: AppSettings) -> list[dict]:
    definitions = configured_switches(app_settings)
    states = await asyncio.gather(
        *(read_switch_state(home_assistant, definition.entity_id) for definition in definitions)
    )
    return [describe_switch(definition, state) for definition, state in zip(definitions, states, strict=True)]


def find_switch_or_404(key: str, app_settings: Settings) -> SwitchDefinition:
    definition = find_switch(key, app_settings)
    if definition is None:
        raise HTTPException(404, "Switch not found")
    return definition


async def refuse_without_required_switch(
    definition: SwitchDefinition, home_assistant: HomeAssistant, app_settings: Settings
) -> None:
    required = find_switch(definition.requires, app_settings) if definition.requires else None
    if required is None:
        return
    if await read_switch_state(home_assistant, required.entity_id) != "on":
        raise HTTPException(409, f"Needs {required.label}")


async def call_switch_service(
    create_client: CreateClient, definition: SwitchDefinition, service: str, app_settings: Settings
) -> None:
    try:
        await _ha_service("homeassistant", service, definition.entity_id, create_client, app_settings)
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


async def turn_switch_on(
    definition: SwitchDefinition, create_client: CreateClient, home_assistant: HomeAssistant, app_settings: Settings
) -> dict:
    await refuse_without_required_switch(definition, home_assistant, app_settings)
    await call_switch_service(create_client, definition, "turn_on", app_settings)
    return {"state": "on"}


async def find_dependents_that_are_on(
    definition: SwitchDefinition, home_assistant: HomeAssistant, app_settings: Settings
) -> list[SwitchDefinition]:
    dependents = find_dependents(configured_switches(app_settings), definition.key)
    states = await asyncio.gather(*(read_switch_state(home_assistant, item.entity_id) for item in dependents))
    return [item for item, state in zip(dependents, states, strict=True) if state == "on"]


async def cut_switch_power(
    definition: SwitchDefinition,
    create_client: CreateClient,
    printer_power: PrinterPowerControl,
    app_settings: Settings,
) -> None:
    """A printer switch that went off is noted at once, so a later failure leaves no unexpected fault."""
    await call_switch_service(create_client, definition, "turn_off", app_settings)
    if definition.is_printer:
        printer_power.note_power_cut()


async def turn_switch_off(
    definition: SwitchDefinition,
    create_client: CreateClient,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: Settings,
) -> dict:
    """What needs this switch goes off first; one that does not stops the switch from going off."""
    dependents = await find_dependents_that_are_on(definition, home_assistant, app_settings)
    for dependent in dependents:
        await cut_switch_power(dependent, create_client, printer_power, app_settings)
    await cut_switch_power(definition, create_client, printer_power, app_settings)
    return {"state": "off", "also_off": [dependent.key for dependent in dependents]}


@router.post("/switches/{key}/on")
async def switch_on(
    key: str, create_client: HttpClientFactory, home_assistant: HomeAssistant, app_settings: AppSettings
) -> dict:
    return await turn_switch_on(find_switch_or_404(key, app_settings), create_client, home_assistant, app_settings)


@router.post("/switches/{key}/off")
async def switch_off(
    key: str,
    create_client: HttpClientFactory,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: AppSettings,
) -> dict:
    return await turn_switch_off(
        find_switch_or_404(key, app_settings), create_client, home_assistant, printer_power, app_settings
    )


@router.get("/power")
async def power_state(create_client: HttpClientFactory, app_settings: AppSettings) -> dict:
    try:
        return {"state": await get_printer_switch_state(app_settings, create_client)}
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/power/on")
async def power_on(create_client: HttpClientFactory, home_assistant: HomeAssistant, app_settings: AppSettings) -> dict:
    return await turn_switch_on(find_printer_switch(app_settings), create_client, home_assistant, app_settings)


@router.post("/power/off")
async def power_off(
    create_client: HttpClientFactory,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: AppSettings,
) -> dict:
    return await turn_switch_off(
        find_printer_switch(app_settings), create_client, home_assistant, printer_power, app_settings
    )


async def _command_printer(moonraker: MoonrakerClient, path: str, answer: dict | None = None, **data: str) -> dict:
    """Post a command to Moonraker; a printer that refuses is a 502."""
    await command_printer(moonraker, path, **data)
    return answer if answer is not None else {"ok": True}


async def _restart_printer(moonraker: MoonrakerClient, printer_power: PrinterPowerControl, path: str) -> dict:
    """A restart that went through makes the loss of Klipper expected for a while."""
    answer = await _command_printer(moonraker, path)
    printer_power.note_expected_restart()
    return answer


@router.post("/restart")
async def restart_klipper(moonraker: Moonraker, printer_power: PrinterPowerControl) -> dict:
    return await _restart_printer(moonraker, printer_power, "/printer/restart")


@router.get("/klipper")
async def klipper_state(moonraker: Moonraker) -> dict:
    """What Klipper says about itself; when Klipper does not answer, what Moonraker says about Klipper."""
    try:
        info = await moonraker.get("/printer/info")
        return {"state": info["state"], "message": info.get("state_message", "")}
    except Exception:
        pass
    try:
        return {"state": (await moonraker.get("/server/info"))["klippy_state"], "message": ""}
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc


LOG_NAMES = ("klippy", "moonraker")


@router.get("/logs/{name}")
async def download_log(name: str, moonraker: Moonraker) -> Response:
    if name not in LOG_NAMES:
        raise HTTPException(404, "Log not found")
    try:
        content = await moonraker.download_log(name)
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc
    headers = {"Content-Disposition": f'attachment; filename="{name}.log"'}
    return Response(content, media_type="text/plain; charset=utf-8", headers=headers)


WEB_CLIENTS = {"fluidd": "Fluidd", "mainsail": "Mainsail"}


def find_installed_clients(config: dict) -> list[str]:
    sections = [name.lower() for name in config if name.startswith("update_manager")]
    return [label for key, label in WEB_CLIENTS.items() if any(key in section for section in sections)]


@router.get("/web_clients")
async def web_clients(moonraker: Moonraker) -> list[dict]:
    """Fluidd or Mainsail, when the printer host has one: they are served on the host's own address."""
    try:
        config = (await moonraker.get("/server/config"))["config"]
    except Exception:
        return []
    parts = urlsplit(moonraker.base_url)
    return [{"name": name, "url": f"{parts.scheme}://{parts.hostname}"} for name in find_installed_clients(config)]


@router.post("/firmware_restart")
async def firmware_restart(moonraker: Moonraker, printer_power: PrinterPowerControl) -> dict:
    return await _restart_printer(moonraker, printer_power, "/printer/firmware_restart")


@router.post("/emergency_stop")
async def emergency_stop(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/emergency_stop")


@router.post("/pause")
async def pause_print(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/print/pause")


@router.post("/resume")
async def resume_print(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/print/resume")


@router.post("/cancel")
async def cancel_print(moonraker: Moonraker) -> dict:
    return await _command_printer(moonraker, "/printer/print/cancel")


async def power_on_for_print(
    create_client: CreateClient,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: Settings,
) -> None:
    """A printer that is off is switched on first, and the print waits until Klipper is ready."""
    printer = find_printer_switch(app_settings)
    if await read_switch_state(home_assistant, printer.entity_id) != "off":
        return
    await turn_switch_on(printer, create_client, home_assistant, app_settings)
    if not await printer_power.wait_until_ready():
        raise HTTPException(502, "The printer was switched on, but Klipper did not get ready: try again in a minute")


@router.post("/print")
async def start_print(
    filename: str,
    moonraker: Moonraker,
    create_client: HttpClientFactory,
    home_assistant: HomeAssistant,
    printer_power: PrinterPowerControl,
    app_settings: AppSettings,
) -> dict:
    await power_on_for_print(create_client, home_assistant, printer_power, app_settings)
    return await _command_printer(
        moonraker, "/printer/print/start", {"ok": True, "filename": filename}, filename=filename
    )
