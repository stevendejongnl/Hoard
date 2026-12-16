"""The read model of the print details, run on a real SQLite file."""

import pytest_asyncio

from app.db import Database
from app.printing.composition import SqlitePrintDetailCounts, SqlitePrintJobRepository, SqlitePrintPhotoRepository
from tests.database_registry import create_initialised_database


@pytest_asyncio.fixture
async def database(tmp_path) -> Database:
    return await create_initialised_database(str(tmp_path / "counts.db"))


async def test_print_detail_counts_tell_notes_from_photos_per_job(database):
    await SqlitePrintJobRepository(database).get_or_create_print_job("with-detail")
    photos = SqlitePrintPhotoRepository(database)
    await photos.add_print_photo("with-detail", "a.jpg", "upload")
    await photos.add_print_photo("with-detail", "b.jpg", "upload")
    await photos.add_print_photo("photos-only", "c.jpg", "upload")

    counts = await SqlitePrintDetailCounts(database).get_print_detail_counts(["with-detail", "photos-only", "nothing"])

    assert counts == {
        "with-detail": {"has_detail": True, "photo_count": 2},
        "photos-only": {"has_detail": False, "photo_count": 1},
        "nothing": {"has_detail": False, "photo_count": 0},
    }


async def test_print_detail_counts_of_no_jobs_is_empty(database):
    assert await SqlitePrintDetailCounts(database).get_print_detail_counts([]) == {}
