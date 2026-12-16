"""One contract for every store of the print jobs and photos: the in-memory one and the SQLite one answer the same."""

import inspect
import sqlite3
from typing import NamedTuple

import pytest
import pytest_asyncio

from app.db import Database
from app.main import app
from app.ports import DatabasePort
from app.printing.composition import (
    InMemoryPrintJobRepository,
    InMemoryPrintPhotoRepository,
    SqlitePrintDetailCounts,
    SqlitePrintJobRepository,
    SqlitePrintPhotoRepository,
    create_print_schema,
)
from app.printing.contracts import PrintJobRepository, PrintPhotoRepository
from tests.database_registry import create_initialised_database
from tests.test_db_schema import create_old_database

NEW_JOB = {"job_id": "a", "notes": None, "settings": None, "created_at": 1000, "gcode_meta": None, "end_time": None}


class Clock:
    def __init__(self) -> None:
        self.now = 1000.5

    def __call__(self) -> float:
        return self.now


class Records(NamedTuple):
    jobs: PrintJobRepository
    photos: PrintPhotoRepository
    clock: Clock


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def records(request, tmp_path) -> Records:
    clock = Clock()
    if request.param == "in_memory":
        jobs = InMemoryPrintJobRepository(clock)
        return Records(jobs, InMemoryPrintPhotoRepository(jobs, clock), clock)
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return Records(SqlitePrintJobRepository(database, clock), SqlitePrintPhotoRepository(database, clock), clock)


async def add_photo_at(records: Records, moment: int, job_id: str = "a", source: str = "webcam") -> int:
    records.clock.now = moment
    return (await records.photos.add_print_photo(job_id, f"{moment}.jpg", source))["id"]


async def times_of(records: Records, job_id: str = "a") -> list[int]:
    return [photo["captured_at"] for photo in await records.photos.list_print_photos(job_id)]


async def test_a_job_that_is_asked_for_the_first_time_is_stored_empty(records):
    assert await records.jobs.get_or_create_print_job("a") == NEW_JOB


async def test_a_job_keeps_the_moment_it_was_made(records):
    await records.jobs.get_or_create_print_job("a")
    records.clock.now = 2000
    assert await records.jobs.get_or_create_print_job("a") == NEW_JOB


async def test_the_notes_the_settings_and_the_gcode_metadata_of_a_job_are_stored(records):
    await records.jobs.get_or_create_print_job("a")
    changes = {"notes": "good", "settings": '{"nozzle": "0.4"}', "gcode_meta": '{"layers": 3}'}
    updated = await records.jobs.update_print_job("a", changes)
    expected = {**NEW_JOB, "notes": "good", "settings": {"nozzle": "0.4"}, "gcode_meta": {"layers": 3}}
    assert updated == expected
    assert await records.jobs.get_or_create_print_job("a") == expected


async def test_stored_text_that_is_not_json_reads_as_nothing(records):
    await records.jobs.get_or_create_print_job("a")
    updated = await records.jobs.update_print_job("a", {"settings": "{", "gcode_meta": "no"})
    assert (updated["settings"], updated["gcode_meta"]) == (None, None)


async def test_an_update_leaves_the_other_fields_of_a_job_alone(records):
    await records.jobs.get_or_create_print_job("a")
    assert await records.jobs.update_print_job("a", {"end_time": 5, "created_at": 5, "job_id": "b"}) == NEW_JOB


async def test_an_update_of_a_job_that_is_not_stored_yet_makes_it_without_the_fields(records):
    assert await records.jobs.update_print_job("a", {"notes": "lost"}) == NEW_JOB


async def test_the_end_time_of_a_job_is_set_once(records):
    await records.jobs.get_or_create_print_job("a")
    await records.jobs.set_print_end_time("a", 500)
    await records.jobs.set_print_end_time("a", 900)
    assert (await records.jobs.get_or_create_print_job("a"))["end_time"] == 500


async def test_an_end_time_does_not_make_a_job(records):
    await records.jobs.set_print_end_time("a", 500)
    await records.jobs.bulk_set_print_end_times({"b": 500})
    assert (await records.jobs.get_or_create_print_job("a"))["end_time"] is None
    assert (await records.jobs.get_or_create_print_job("b"))["end_time"] is None


async def test_many_end_times_fill_only_the_jobs_without_one(records):
    await records.jobs.get_or_create_print_job("a")
    await records.jobs.get_or_create_print_job("b")
    await records.jobs.set_print_end_time("a", 500)
    await records.jobs.bulk_set_print_end_times({"a": 900, "b": 900})
    await records.jobs.bulk_set_print_end_times({})
    assert (await records.jobs.get_or_create_print_job("a"))["end_time"] == 500
    assert (await records.jobs.get_or_create_print_job("b"))["end_time"] == 900


async def test_a_new_photo_is_returned_with_its_number_and_moment(records):
    photo = await records.photos.add_print_photo("a", "one.jpg", "upload")
    assert photo == {"id": 1, "job_id": "a", "filename": "one.jpg", "source": "upload", "captured_at": 1000}


async def test_the_photos_of_a_job_are_listed_oldest_first(records):
    await add_photo_at(records, 30)
    await add_photo_at(records, 10)
    await add_photo_at(records, 20, job_id="b")
    assert await times_of(records) == [10, 30]


async def test_a_deleted_photo_is_gone_and_its_number_is_not_used_again(records):
    first = await add_photo_at(records, 10)
    await records.photos.delete_print_photo(first)
    await records.photos.delete_print_photo(99)
    assert await records.photos.list_print_photos("a") == []
    assert await add_photo_at(records, 20) == first + 1


async def test_cleaning_up_removes_the_webcam_photos_taken_long_after_the_end(records):
    await records.jobs.get_or_create_print_job("a")
    await records.jobs.set_print_end_time("a", 100)
    for moment in (150, 151):
        await add_photo_at(records, moment)
    await add_photo_at(records, 900, source="upload")
    await add_photo_at(records, 900, job_id="without-row")
    await records.jobs.get_or_create_print_job("open")
    await add_photo_at(records, 900, job_id="open")
    assert await records.photos.cleanup_stale_webcam_photos(grace_s=50) == 1
    assert await times_of(records) == [150, 900]
    assert await times_of(records, "without-row") == [900]
    assert await times_of(records, "open") == [900]


async def test_cleaning_up_allows_an_hour_without_a_grace(records):
    await records.jobs.get_or_create_print_job("a")
    await records.jobs.set_print_end_time("a", 100)
    await add_photo_at(records, 3700)
    await add_photo_at(records, 3701)
    assert await records.photos.cleanup_stale_webcam_photos() == 1
    assert await times_of(records) == [3700]


async def test_the_stale_webcam_photos_of_one_job_are_removed_by_its_end_time(records):
    for moment in (150, 151):
        await add_photo_at(records, moment)
    await add_photo_at(records, 900, source="upload")
    await add_photo_at(records, 900, job_id="b")
    assert await records.photos.delete_stale_webcam_photos("a", 100, grace_s=50) == 1
    assert await times_of(records) == [150, 900]
    assert await times_of(records, "b") == [900]


async def test_the_print_schema_step_keeps_the_rows_of_an_existing_database(tmp_path):
    path = str(tmp_path / "old.db")
    create_old_database(path)
    database = await create_initialised_database(path, schema_steps=(create_print_schema,))
    await SqlitePrintPhotoRepository(database).add_print_photo("job1", "one.jpg", "upload")
    await database.initialise()
    job = await SqlitePrintJobRepository(database).get_or_create_print_job("job1")
    assert (job["notes"], job["settings"], job["created_at"]) == ("n", {"a": 1}, 333)
    assert len(await SqlitePrintPhotoRepository(database).list_print_photos("job1")) == 1


@pytest.mark.parametrize("table", ["print_jobs", "print_photos"])
async def test_the_database_makes_no_print_table_without_the_print_schema_step(tmp_path, table):
    path = str(tmp_path / "bare.db")
    await create_initialised_database(path, schema_steps=())
    connection = sqlite3.connect(path)
    try:
        assert connection.execute("SELECT count(*) FROM sqlite_master WHERE name = ?", (table,)).fetchone() == (0,)
    finally:
        connection.close()


async def test_the_app_keeps_the_prints_in_sqlite(database):
    assert isinstance(app.state.print_job_repository, SqlitePrintJobRepository)
    assert isinstance(app.state.print_photo_repository, SqlitePrintPhotoRepository)
    assert isinstance(app.state.print_detail_counts, SqlitePrintDetailCounts)


def test_neither_the_database_nor_its_port_knows_the_print_jobs_or_photos():
    names = [name for name, _ in inspect.getmembers(Database) + inspect.getmembers(DatabasePort)]
    words = ("print_job", "print_photo", "print_end", "webcam_photo", "print_detail")
    assert [name for name in names if any(word in name for word in words)] == []
