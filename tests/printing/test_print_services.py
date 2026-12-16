"""The use cases of the print history, the print detail and the photos, with hand-written fakes of their ports."""

from pathlib import Path

import pytest

from app.printing.application.cost_booking import CostSources
from app.printing.application.cost_restore import CostRestore
from app.printing.application.history_page import HistoryPage
from app.printing.application.photo_album import PhotoAlbum
from app.printing.application.print_detail import PrintDetails
from app.printing.application.spool_assignment import SpoolAssignment
from app.printing.domain.print_errors import (
    CostsNotRecalculatedError,
    HistoryUnreachableError,
    InvalidJobIdError,
    JobNotFoundError,
    JobTimesMissingError,
    NoSpoolAssignedError,
    PhotoNotFoundError,
    SpoolNotFoundError,
)
from app.printing.infrastructure.in_memory_print_jobs import InMemoryPrintJobRepository
from app.printing.infrastructure.in_memory_print_photos import InMemoryPrintPhotoRepository
from app.projects.composition import InMemoryProjectRepository
from app.spools.composition import InMemorySpoolRepository
from tests.route_fakes import FakeHomeAssistant, FakeInflux, FakeMoonraker
from tests.spools.spool_fakes import FakeSpoolCache


class FakePhotoFiles:
    def __init__(self) -> None:
        self.written: dict[Path, bytes] = {}
        self.folders: list[str] = []
        self.failure: Exception | None = None

    def create_folder(self, job_id: str) -> Path:
        self.folders.append(job_id)
        return Path(job_id)

    def write(self, folder: Path, filename: str, content: bytes) -> None:
        self.written[folder / filename] = content

    def remove(self, folder: Path, filename: str) -> None:
        if self.failure:
            raise self.failure
        self.written.pop(folder / filename, None)

    def find(self, job_id: str, filename: str) -> Path | None:
        path = Path(job_id) / filename
        return path if path in self.written else None


def create_album(files: FakePhotoFiles, cache: FakeSpoolCache) -> PhotoAlbum:
    return PhotoAlbum(InMemoryPrintPhotoRepository(InMemoryPrintJobRepository()), files, cache)


async def read_content() -> bytes:
    return b"jpeg"


def sources(job: dict | Exception) -> CostSources:
    answer = job if isinstance(job, Exception) else {"job": job}
    moonraker = FakeMoonraker({"/server/history/job": answer})
    return CostSources(moonraker, FakeInflux(), FakeHomeAssistant())


async def test_a_history_page_of_a_printer_that_does_not_answer_is_unreachable() -> None:
    page = HistoryPage(
        FakeMoonraker({"/server/history/list": RuntimeError("down")}),
        FakeInflux(),
        None,
        InMemorySpoolRepository(),
        InMemoryProjectRepository(),
        FakeSpoolCache(),
    )
    with pytest.raises(HistoryUnreachableError):
        await page.list_page(20, 0)


async def test_assigning_an_unknown_spool_is_refused() -> None:
    assignment = SpoolAssignment(sources({}), InMemorySpoolRepository(), InMemoryProjectRepository(), FakeSpoolCache())
    with pytest.raises(SpoolNotFoundError):
        await assignment.assign("a", 99)


async def test_recalculating_a_print_without_a_spool_is_refused() -> None:
    assignment = SpoolAssignment(sources({}), InMemorySpoolRepository(), InMemoryProjectRepository(), FakeSpoolCache())
    with pytest.raises(NoSpoolAssignedError):
        await assignment.recalculate("a")


async def test_a_recalculation_that_fails_still_invalidates_the_print_and_is_reported() -> None:
    spools = InMemorySpoolRepository()
    spool = await spools.create_spool(
        {"brand": "b", "material": "PLA", "color": "c", "cost_per_gram": 0.02, "initial_weight_g": 1000}
    )
    await spools.link_print_spool("a", spool["id"], 4.0)
    cache = FakeSpoolCache()
    assignment = SpoolAssignment(sources(RuntimeError("down")), spools, InMemoryProjectRepository(), cache)
    with pytest.raises(CostsNotRecalculatedError):
        await assignment.recalculate("a")
    assert cache.invalidated == ["spools:list", "print:a"]
    assert cache.invalidated_prefixes == ["history:"]


@pytest.mark.parametrize(
    ("job", "error"), [({}, JobNotFoundError), ({"start_time": 0, "end_time": 5}, JobTimesMissingError)]
)
async def test_restoring_needs_a_job_with_both_times(job: dict, error: type[Exception]) -> None:
    restore = CostRestore(sources(job), InMemorySpoolRepository(), FakeSpoolCache())
    with pytest.raises(error):
        await restore.restore("a")


async def test_an_update_without_fields_keeps_the_cached_detail() -> None:
    cache = FakeSpoolCache()
    details = PrintDetails(
        FakeMoonraker(),
        FakeInflux(),
        InMemoryPrintJobRepository(),
        InMemoryPrintPhotoRepository(InMemoryPrintJobRepository()),
        InMemorySpoolRepository(),
        InMemoryProjectRepository(),
        None,
        cache,
    )
    await details.update("a", {"notes": None, "settings": None})
    assert cache.invalidated == []
    await details.update("a", {"notes": "good", "settings": None})
    assert cache.invalidated == ["print:a"]


async def test_an_uploaded_photo_is_written_to_the_folder_of_its_job_and_recorded() -> None:
    files, cache = FakePhotoFiles(), FakeSpoolCache()
    photo = await create_album(files, cache).add("a", "shot.jpg", read_content)
    assert files.written == {Path("a") / photo["filename"]: b"jpeg"}
    assert cache.invalidated == ["print:a"]


async def test_a_job_id_that_leaves_its_folder_gets_no_folder_and_no_file() -> None:
    files = FakePhotoFiles()
    album = create_album(files, FakeSpoolCache())
    with pytest.raises(InvalidJobIdError):
        await album.add("..", "shot.jpg", read_content)
    with pytest.raises(PhotoNotFoundError):
        album.find_file("..", "shot.jpg")
    with pytest.raises(PhotoNotFoundError):
        album.find_file("a", "..")
    assert (files.folders, files.written) == ([], {})


async def test_a_photo_record_is_deleted_even_when_its_file_cannot_be_removed() -> None:
    files = FakePhotoFiles()
    album = create_album(files, FakeSpoolCache())
    photo = await album.add("a", "shot.jpg", read_content)
    files.failure = OSError("read only")
    await album.delete("a", photo["id"])
    assert await album.list_photos("a") == []
    with pytest.raises(PhotoNotFoundError):
        await album.delete("a", photo["id"])


def test_a_photo_that_cannot_be_removed_for_a_bad_job_id_is_logged_with_the_reason(
    caplog: pytest.LogCaptureFixture,
) -> None:
    album = create_album(FakePhotoFiles(), FakeSpoolCache())
    album.remove_file("bad\\id", "x.jpg")
    assert caplog.messages == ["prints: failed to delete photo file x.jpg: 422: Invalid job id"]
