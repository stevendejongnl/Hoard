"""The routes of the switches and of the printer power: list, turn on and off, and the power of the printer itself."""

import asyncio
from collections.abc import Callable

import httpx
from fastapi import APIRouter, HTTPException

from app.bootstrap.settings import Settings
from app.home_assistant import get_printer_switch_state
from app.power.application.configured_switches import configured_switches, find_printer_switch, find_switch
from app.power.domain.switches import SwitchDefinition, find_dependents
from app.routes.dependencies import AppSettings, HomeAssistant, HttpClientFactory, PrinterPowerControl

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
