"""The one file of the printing context that sees all its layers.

The database runs the schema step of the printing context. The composition root builds the repositories of the print
jobs and photos, the thumbnail cache, the adapters of the file and photo routes, the tracker of the printer state and the services that record prints.
The app includes the chunk, file, history and print routers, registers the handlers of the printer, and starts the
reconcile of the history, the poller of the printer state and the reaper of abandoned uploads.
"""

import asyncio
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

from app.ports import EnergyReadingsPort
from app.printing.application.cost_recording import CostRecording
from app.printing.application.gcode_meta_reader import extract_gcode_meta
from app.printing.application.history_reconciler import HistoryReconciler
from app.printing.application.ports import (
    GcodeMetaExtractor,
    PrinterStatusSource,
    PrintingAdapters,
    PrintJobRepository,
    PrintPhotoRepository,
    RecordedCosts,
    TaskStarter,
    UtcNow,
)
from app.printing.application.print_recorder import PrintRecorder
from app.printing.application.printer_state_poller import poll_printer_state
from app.printing.application.printer_state_tracker import PrinterStateTracker
from app.printing.application.spool_charging import SpoolCharging
from app.printing.application.webcam_snapshot import SnapshotTaker
from app.printing.infrastructure.chunk_reaper import run_chunk_reaper
from app.printing.infrastructure.disk_chunk_store import DiskChunkStore
from app.printing.infrastructure.disk_photo_files import DiskPhotoFiles
from app.printing.infrastructure.disk_snapshot_files import DiskSnapshotFiles
from app.printing.infrastructure.in_memory_print_jobs import InMemoryPrintJobRepository
from app.printing.infrastructure.in_memory_print_photos import InMemoryPrintPhotoRepository
from app.printing.infrastructure.printer_gateway import MoonrakerPrintedJobs, MoonrakerThumbnailFiles, read_file_start
from app.printing.infrastructure.schema import create_print_schema
from app.printing.infrastructure.sqlite_print_detail_counts import SqlitePrintDetailCounts
from app.printing.infrastructure.sqlite_print_jobs import SqlitePrintJobRepository
from app.printing.infrastructure.sqlite_print_photos import SqlitePrintPhotoRepository
from app.printing.infrastructure.stl_thumbnail_renderer import render_stl_thumbnails_in_worker
from app.printing.infrastructure.thumbnail_cache import ThumbnailCache
from app.printing.infrastructure.webcam_gateway import MoonrakerWebcam
from app.printing.interface.chunk_routes import router as chunk_router
from app.printing.interface.dependencies import provide_chunk_directory
from app.printing.interface.file_routes import router as file_router
from app.printing.interface.history_events import handle_history_changed
from app.printing.interface.history_routes import router as history_router
from app.printing.interface.print_routes import router as print_router
from app.projects.contracts import ProjectRepository
from app.shared.application.ports import Cache, Clock, EventPublisher, Sleep
from app.spools.contracts import PrintSpools


def printing_adapters() -> PrintingAdapters:
    return PrintingAdapters(
        chunk_store=DiskChunkStore,
        thumbnail_files=MoonrakerThumbnailFiles,
        read_file_start=read_file_start,
        render_stl_thumbnails=render_stl_thumbnails_in_worker,
        photo_files=DiskPhotoFiles,
    )


@dataclass(frozen=True)
class RecordingServices:
    print_recorder: PrintRecorder
    cost_recording: CostRecording
    history_reconciler: HistoryReconciler
    snapshot_taker: SnapshotTaker


def build_print_recording(
    *,
    moonraker_client: Any,
    influx_client: RecordedCosts,
    event_hub: EventPublisher,
    home_assistant: EnergyReadingsPort,
    print_jobs: PrintJobRepository,
    print_photos: PrintPhotoRepository,
    print_spools: PrintSpools,
    projects: ProjectRepository,
    cache_store: Cache,
    database_path: str,
    gcode_meta_extractor: GcodeMetaExtractor | None = None,
    sleep: Sleep = asyncio.sleep,
    start_task: TaskStarter = asyncio.create_task,
    now: UtcNow = lambda: datetime.now(UTC),
    epoch_seconds: Clock = time.time,
    http_client_factory: Callable[[], Any] | None = None,
) -> RecordingServices:
    """The services that record prints; the live path and the reconcile share what is being recorded."""
    printed_jobs = MoonrakerPrintedJobs(moonraker_client)
    snapshot_taker = SnapshotTaker(
        MoonrakerWebcam(moonraker_client, http_client_factory),
        DiskSnapshotFiles(Path(database_path).parent / "photos", epoch_seconds),
        print_photos,
    )
    cost_recording = CostRecording(
        printed_jobs=printed_jobs,
        energy=home_assistant,
        ledger=influx_client,
        events=event_hub,
        print_jobs=print_jobs,
        print_spools=print_spools,
        projects=projects,
        cache=cache_store,
        snapshots=snapshot_taker,
        extract_gcode_meta=gcode_meta_extractor or partial(extract_gcode_meta, moonraker=moonraker_client),
        sleep=sleep,
        start_task=start_task,
        now=now,
        recording=set(),
    )
    charging = SpoolCharging(printed_jobs, print_spools)
    return RecordingServices(
        print_recorder=PrintRecorder(cost_recording, charging),
        cost_recording=cost_recording,
        history_reconciler=HistoryReconciler(cost_recording, charging, print_photos),
        snapshot_taker=snapshot_taker,
    )


def build_chunk_reaper() -> Coroutine[Any, Any, None]:
    return run_chunk_reaper(provide_chunk_directory(), time.time)


def build_printer_state_poller(moonraker_client: PrinterStatusSource) -> Coroutine[Any, Any, None]:
    return poll_printer_state(moonraker_client=moonraker_client)


async def handle_klippy_ready(moonraker_client: Any, params: list[Any]) -> None:
    """Klipper reconnected — re-seed state immediately."""
    asyncio.create_task(moonraker_client._seed_initial_state())


def register_ws_handlers(tracker: PrinterStateTracker, moonraker_client: Any) -> None:
    moonraker_client.on("notify_status_update", tracker.handle_status_update)
    moonraker_client.on("notify_klippy_ready", partial(handle_klippy_ready, moonraker_client))


def register_history_handlers(print_recorder: PrintRecorder, moonraker_client: Any) -> None:
    moonraker_client.on("notify_history_changed", partial(handle_history_changed, target=print_recorder))


__all__ = [
    "InMemoryPrintJobRepository",
    "InMemoryPrintPhotoRepository",
    "PrintRecorder",
    "PrinterStateTracker",
    "RecordingServices",
    "SqlitePrintDetailCounts",
    "SqlitePrintJobRepository",
    "SqlitePrintPhotoRepository",
    "ThumbnailCache",
    "build_chunk_reaper",
    "build_print_recording",
    "build_printer_state_poller",
    "chunk_router",
    "create_print_schema",
    "file_router",
    "history_router",
    "print_router",
    "printing_adapters",
    "register_history_handlers",
    "register_ws_handlers",
]
