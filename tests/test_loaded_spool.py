"""One spool is loaded at a time; a print keeps the spool it started with and takes its filament off it."""

import sqlite3
from datetime import UTC, datetime

from httpx import AsyncClient

from app.db import Database
from app.printing.composition import (
    RecordingServices,
    SqlitePrintJobRepository,
    SqlitePrintPhotoRepository,
    build_print_recording,
)
from app.printing.interface.history_events import drain_history_tasks, handle_history_changed
from app.projects.composition import SqliteProjectRepository
from app.spools.composition import SqliteSpoolRepository
from app.spools.contracts import PrintSpools
from tests.database_registry import create_initialised_database
from tests.printing.test_recorder import World, completed_job
from tests.route_fakes import FakeHomeAssistant, FakeInflux, FakeMoonraker, install_fakes
from tests.settings_fakes import isolated_settings
from tests.spools.test_spool_routes import SPOOL

PETG = {**SPOOL, "material": "PETG", "cost_per_gram": 0.05, "current_weight_g": 500, "tag_id": None}
PLA = {**SPOOL, "tag_id": None}


async def read_spool(spool_repository: SqliteSpoolRepository, spool_id: int) -> dict:
    return next(spool for spool in await spool_repository.list_spools() if spool["id"] == spool_id)


async def read_loaded_ids(spool_repository: SqliteSpoolRepository) -> list[int]:
    return [spool["id"] for spool in await spool_repository.list_spools() if spool["active"]]


def recorder_on_the_database(
    database: Database, spool_repository: SqliteSpoolRepository
) -> tuple[World, RecordingServices]:
    world = World()
    target = build_print_recording(
        moonraker_client=world.moonraker,
        influx_client=world.influx,
        event_hub=world.hub,
        home_assistant=world.home_assistant,
        print_jobs=SqlitePrintJobRepository(database),
        print_photos=SqlitePrintPhotoRepository(database),
        print_spools=PrintSpools(spool_repository, world.cache),
        projects=SqliteProjectRepository(database),
        cache_store=world.cache,
        database_path=isolated_settings().database_path,
        gcode_meta_extractor=world.extract_gcode_meta,
        sleep=world.sleep,
        start_task=world.create_task,
        now=lambda: datetime.fromtimestamp(1_700_003_600, tz=UTC),
    )
    return world, target


# ── one loaded spool ─────────────────────────────────────────────────────────


async def test_a_new_spool_in_use_takes_the_place_of_the_other(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    await client.post("/api/spools", json={**PLA, "active": True})
    second = (await client.post("/api/spools", json={**PETG, "active": True})).json()
    assert await read_loaded_ids(spool_repository) == [second["id"]]


async def test_updating_an_unknown_spool_leaves_the_loaded_spool_alone(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    spool = await spool_repository.create_spool({**PLA, "notes": None, "active": 1})
    assert (await client.patch("/api/spools/99", json={"active": True})).status_code == 404
    assert await read_loaded_ids(spool_repository) == [spool["id"]]


async def test_a_database_with_several_spools_in_use_keeps_the_newest(tmp_path):
    path = str(tmp_path / "several.db")
    database = await create_initialised_database(path)
    with sqlite3.connect(path) as connection:
        connection.execute("DROP INDEX idx_spools_one_active")
        connection.executemany(
            "INSERT INTO spools (id, brand, material, color, cost_per_gram, initial_weight_g, current_weight_g,"
            " active, created_at) VALUES (?, 'B', 'PLA', 'c', 0.01, 1000, 1000, 1, ?)",
            [(1, 300), (2, 100), (3, 200)],
        )
    await database.initialise()
    assert await read_loaded_ids(SqliteSpoolRepository(database)) == [1]


# ── the spool of a print ─────────────────────────────────────────────────────


async def test_a_print_keeps_the_spool_it_started_with(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    first = (await client.post("/api/spools", json={**PLA, "active": True})).json()
    second = (await client.post("/api/spools", json=PETG)).json()
    world, target = recorder_on_the_database(database, spool_repository)
    await target.print_recorder.note_print_start(completed_job(status="in_progress", end_time=0))
    await client.patch(f"/api/spools/{second['id']}", json={"active": True})
    await target.print_recorder.finish_print(completed_job())

    ((_, written),) = world.journal.named("influx.write_print_job")
    assert written["spool_id"] == first["id"]
    assert (await spool_repository.get_print_spool("job1"))["spool_id"] == first["id"]


async def test_the_start_of_a_print_records_no_cost(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    await client.post("/api/spools", json={**PLA, "active": True})
    world, target = recorder_on_the_database(database, spool_repository)
    await target.print_recorder.note_print_start(completed_job(status="in_progress", end_time=0))
    assert world.journal.calls == []


async def test_a_finished_print_takes_its_filament_off_the_spool_once(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    spool = (await client.post("/api/spools", json={**PLA, "active": True})).json()
    _, target = recorder_on_the_database(database, spool_repository)
    await target.print_recorder.note_print_start(completed_job(status="in_progress", end_time=0))
    await target.print_recorder.finish_print(completed_job())
    await target.print_recorder.finish_print(completed_job())
    assert (await read_spool(spool_repository, spool["id"]))["current_weight_g"] == 890


async def test_a_cancelled_print_takes_off_what_it_used_and_has_no_cost(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    spool = (await client.post("/api/spools", json={**PLA, "active": True})).json()
    world, target = recorder_on_the_database(database, spool_repository)
    await target.print_recorder.finish_print(completed_job(status="cancelled", filament_used=1000.0))
    assert (await read_spool(spool_repository, spool["id"]))["current_weight_g"] == 897.02
    assert world.journal.named("influx.write_print_job") == []


async def test_reconcile_charges_a_print_that_ended_while_hoard_was_away(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    spool = (await client.post("/api/spools", json={**PLA, "active": True})).json()
    world, target = recorder_on_the_database(database, spool_repository)
    await target.print_recorder.note_print_start(completed_job(status="in_progress", end_time=0))
    world.moonraker.history_jobs = [completed_job(status="cancelled", filament_used=1000.0)]
    await target.history_reconciler.startup_reconcile()
    await target.history_reconciler.startup_reconcile()
    assert (await read_spool(spool_repository, spool["id"]))["current_weight_g"] == 897.02


async def test_reconcile_does_not_charge_a_print_whose_start_was_not_seen(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    spool = (await client.post("/api/spools", json={**PLA, "active": True})).json()
    world, target = recorder_on_the_database(database, spool_repository)
    world.moonraker.history_jobs = [completed_job()]
    await target.history_reconciler.startup_reconcile()
    assert (await read_spool(spool_repository, spool["id"]))["current_weight_g"] == 900


class RecordingTarget:
    """Takes the place of the recorder in the history events and records what each event asked for."""

    def __init__(self) -> None:
        self.seen: list[tuple[str, str]] = []

    async def note_print_start(self, job):
        self.seen.append(("start", job["job_id"]))

    async def finish_print(self, job):
        self.seen.append(("finish", job["job_id"]))


async def test_history_events_note_the_start_and_record_the_finish():
    target = RecordingTarget()
    await handle_history_changed([{"action": "added", "job": {"job_id": "a"}}], target)
    await handle_history_changed([{"action": "finished", "job": {"job_id": "a"}}], target)
    await drain_history_tasks()
    assert target.seen == [("start", "a"), ("finish", "a")]


# ── reassigning ──────────────────────────────────────────────────────────────


async def test_reassigning_a_print_moves_the_filament_to_the_other_spool(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    first = (await client.post("/api/spools", json={**PLA, "active": True})).json()
    second = (await client.post("/api/spools", json=PETG)).json()
    _, target = recorder_on_the_database(database, spool_repository)
    await target.print_recorder.finish_print(completed_job())
    await spool_repository.link_print_spool("job1", second["id"], 10.0)
    assert (await read_spool(spool_repository, first["id"]))["current_weight_g"] == 900
    assert (await read_spool(spool_repository, second["id"]))["current_weight_g"] == 490


async def test_reassigning_keeps_the_measured_electricity_and_updates_the_project(
    client: AsyncClient,
    spool_repository: SqliteSpoolRepository,
    project_repository: SqliteProjectRepository,
    provider_overrides,
):
    spool = (await client.post("/api/spools", json=PETG)).json()
    await spool_repository.link_print_spool("a", None, 20.0)
    project = await project_repository.create_project("Lamp")
    await project_repository.add_project_print(project["id"], None, "a", 1.0, 1.0, 1.0)
    job = {"job_id": "a", "filename": "part.gcode", "end_time": 1_700_000_000, "print_duration": 3600}
    influx = FakeInflux()
    influx.by_end_time[("part.gcode", 1_700_000_000)] = {
        "avg_watts": 190.0,
        "avg_eur_per_kwh": 0.4,
        "cost_electricity": 0.18,
    }
    install_fakes(
        provider_overrides,
        moonraker=FakeMoonraker({"/server/history/job": {"job": job}}),
        influx=influx,
        home_assistant=FakeHomeAssistant(energy_kwh=9.0, average_price=9.0),
    )
    await client.patch("/api/history/a/spool", json={"spool_id": spool["id"]})

    written = influx.written[0]
    assert (written["avg_watts"], written["avg_eur_per_kwh"], written["cost_electricity"]) == (190.0, 0.4, 0.18)
    assert (written["cost_filament"], written["cost_total"]) == (1.0, 1.18)
    assert (await project_repository.get_project(project["id"]))["total_cost"] == 1.18


async def test_reassigning_refunds_only_what_the_charge_took_off_an_almost_empty_spool(
    client: AsyncClient, database: Database, spool_repository: SqliteSpoolRepository
):
    nearly_empty = (await client.post("/api/spools", json={**PLA, "current_weight_g": 5, "active": True})).json()
    other = (await client.post("/api/spools", json=PETG)).json()
    await spool_repository.note_print_start("job1", nearly_empty["id"])
    await spool_repository.charge_print("job1", 10.0)
    await spool_repository.link_print_spool("job1", other["id"], 10.0)
    assert (await read_spool(spool_repository, nearly_empty["id"]))["current_weight_g"] == 5
