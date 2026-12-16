"""The long-running tasks that start with the app."""

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

from fastapi import FastAPI

from app.detection_setup import build_detection_monitor
from app.health.composition import build_fault_watcher, build_pi_stats_poller
from app.power.contracts import poll_power, read_switch_state_from_hub, watch_auto_power_off, watch_printer_power
from app.printing.composition import build_chunk_reaper, build_printer_state_poller
from app.projects.composition import LinkEnrichment

log = logging.getLogger(__name__)


async def price_recorder_loop(home_assistant: Any) -> None:
    """Record the current electricity price to InfluxDB every 30 minutes."""
    while True:
        await asyncio.sleep(1800)
        try:
            await home_assistant.record_current_price()
        except Exception as exc:
            log.warning("price recorder error: %s", exc)


def start_background_tasks(app: FastAPI) -> list[asyncio.Task]:
    """Start the long-running tasks and return the ones that must be cancelled on shutdown."""
    database = app.state.database
    moonraker = app.state.moonraker
    printer_power = app.state.printer_power
    event_hub = app.state.event_hub
    detection_monitor = build_detection_monitor(
        app.state.settings,
        database,
        event_hub,
        app.state.push_notifier.notify,
        moonraker,
        lambda: event_hub.last_value("printer_state"),
    )
    cancellable_tasks = [
        asyncio.create_task(moonraker.connect_ws()),
        asyncio.create_task(poll_power(home_assistant=app.state.home_assistant, event_hub=event_hub)),
        asyncio.create_task(build_pi_stats_poller(moonraker, event_hub)),
        asyncio.create_task(build_printer_state_poller(moonraker)),
        asyncio.create_task(watch_printer_power(read_switch_state_from_hub(event_hub), printer_power)),
        asyncio.create_task(watch_auto_power_off(app.state.auto_power_off)),
        asyncio.create_task(
            build_fault_watcher(
                app.state.system_fault_repository,
                moonraker,
                printer_power.is_expected_off,
                event_hub,
                read_extra_faults=detection_monitor.faults if detection_monitor else list,
            )
        ),
    ]
    if detection_monitor:
        cancellable_tasks.append(asyncio.create_task(detection_monitor.run()))
    # Full backfill on startup, then quick reconcile every 5 minutes
    cancellable_tasks.extend(
        [
            asyncio.create_task(run_logged("startup reconcile", app.state.history_reconciler.startup_reconcile())),
            asyncio.create_task(app.state.history_reconciler.periodic_reconcile()),
            asyncio.create_task(
                run_logged(
                    "link enrichment",
                    LinkEnrichment(
                        app.state.project_repository, app.state.cache, app.state.link_reader
                    ).enrich_existing_links(),
                )
            ),
            asyncio.create_task(price_recorder_loop(app.state.home_assistant)),
            asyncio.create_task(build_chunk_reaper()),
        ]
    )
    return cancellable_tasks


async def run_logged(name: str, work: Coroutine[Any, Any, Any]) -> None:
    """Run a one-shot task so that its failure is logged and not lost."""
    try:
        await work
    except Exception:
        log.exception("background task %s failed", name)
