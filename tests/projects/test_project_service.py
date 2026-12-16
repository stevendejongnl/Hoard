import hashlib

import pytest

from app.projects.application.service import ProjectService
from app.projects.domain.changes import NoProjectChangesError
from app.projects.domain.errors import (
    CoverImageTypeError,
    FileDownloadFailedError,
    GcodeStaysOnPrinterError,
    NoProjectCoverError,
    PrintNotLinkedError,
    PrintReadFailedError,
    ProjectFileMissingError,
    ProjectFileNotFoundError,
    ProjectLinkNotFoundError,
    ProjectNotFoundError,
    ProjectPrintNotFoundError,
)
from app.projects.infrastructure.in_memory_projects import InMemoryProjectRepository
from tests.projects.project_fakes import (
    FakeCostLookup,
    FakeJobReader,
    FakePrinterFiles,
    FakeProjectCache,
    FakeSpawner,
    FakeUploadStore,
)

JOB = {"print_duration": 3600.0, "filename": "part.gcode", "end_time": 1_760_000_000.0}


class Setup:
    def __init__(self, **overrides) -> None:
        self.repository = InMemoryProjectRepository()
        self.cache = FakeProjectCache()
        self.uploads = FakeUploadStore()
        self.printer_files = overrides.get("printer_files") or FakePrinterFiles()
        self.jobs = overrides.get("jobs") or FakeJobReader(JOB)
        self.costs = overrides.get("costs") or FakeCostLookup()
        self.spawner = FakeSpawner()
        self.enriched: list[tuple[int, int, str]] = []
        self.service = ProjectService(
            self.repository,
            self.cache,
            self.uploads,
            self.printer_files,
            self.jobs,
            self.costs,
            self.enrich_link,
            self.spawner,
        )

    async def enrich_link(self, project_id: int, link_id: int, url: str) -> None:
        self.enriched.append((project_id, link_id, url))

    async def project(self) -> int:
        return (await self.repository.create_project("Bracket"))["id"]


async def test_the_list_and_a_project_are_read_through_the_cache():
    setup = Setup()
    project_id = await setup.project()
    assert [row["id"] for row in await setup.service.list_projects()] == [project_id]
    assert (await setup.service.get_project(project_id))["name"] == "Bracket"


async def test_an_unknown_project_is_not_found():
    with pytest.raises(ProjectNotFoundError):
        await Setup().service.get_project(99)


async def test_creating_a_project_clears_the_list():
    setup = Setup()
    created = await setup.service.create_project("Lamp")
    assert created["name"] == "Lamp"
    assert setup.cache.invalidated == ["projects:list"]


async def test_an_update_stores_the_changes_and_clears_the_project():
    setup = Setup()
    project_id = await setup.project()
    result = await setup.service.update_project(project_id, "Lamp", None, False)
    assert result["name"] == "Lamp"
    assert setup.cache.invalidated == ["projects:list", f"project:{project_id}"]


async def test_an_update_without_a_change_is_refused():
    setup = Setup()
    with pytest.raises(NoProjectChangesError):
        await setup.service.update_project(await setup.project(), None, None, False)


async def test_an_update_of_an_unknown_project_is_not_found():
    with pytest.raises(ProjectNotFoundError):
        await Setup().service.update_project(99, "Lamp", None, False)


async def test_deleting_a_project_removes_its_files_except_the_gcode_and_its_covers():
    setup = Setup()
    project_id = await setup.project()
    await setup.repository.add_project_file(project_id, "stl", "/uploads/a.stl", None)
    await setup.repository.add_project_file(project_id, "gcode", "part.gcode", None)
    await setup.service.delete_project(project_id)
    assert setup.uploads.removed == ["/uploads/a.stl"]
    assert setup.uploads.cover_removals == [project_id]
    assert await setup.repository.get_project(project_id) is None
    assert setup.cache.invalidated == ["projects:list", f"project:{project_id}"]


async def test_a_file_is_added_by_name_to_an_existing_project_only():
    setup = Setup()
    with pytest.raises(ProjectNotFoundError):
        await setup.service.add_file(99, "gcode", "part.gcode", None)
    project_id = await setup.project()
    added = await setup.service.add_file(project_id, "gcode", "part.gcode", "Part")
    assert (added["type"], added["filename"], added["label"]) == ("gcode", "part.gcode", "Part")


async def test_an_upload_is_stored_with_its_extension_as_type_and_its_name_as_label():
    setup = Setup()
    project_id = await setup.project()
    added = await setup.service.upload_file(project_id, b"solid", "Bracket.STL", None)
    assert (added["type"], added["label"]) == ("stl", "Bracket.STL")
    assert setup.uploads.files[added["filename"]] == b"solid"
    assert setup.cache.invalidated == ["projects:list", f"project:{project_id}"]


async def test_an_upload_without_a_name_has_the_type_file_and_takes_the_given_label():
    setup = Setup()
    added = await setup.service.upload_file(await setup.project(), b"x", None, "Mine")
    assert (added["type"], added["label"]) == ("file", "Mine")


async def test_an_upload_to_an_unknown_project_stores_nothing():
    setup = Setup()
    with pytest.raises(ProjectNotFoundError):
        await setup.service.upload_file(99, b"x", "a.stl", None)
    assert setup.uploads.files == {}


async def test_a_printer_file_is_copied_into_the_project_under_its_base_name():
    setup = Setup(printer_files=FakePrinterFiles({"models/box.3mf": b"zip"}))
    project_id = await setup.project()
    added = await setup.service.import_printer_file(project_id, "models/box.3mf", None)
    assert (added["type"], added["label"]) == ("3mf", "models/box.3mf")
    assert setup.uploads.files[added["filename"]] == b"zip"
    assert added["filename"].endswith("_box.3mf")


async def test_a_gcode_file_is_not_copied_from_the_printer():
    setup = Setup()
    with pytest.raises(GcodeStaysOnPrinterError):
        await setup.service.import_printer_file(await setup.project(), "part.gcode", None)
    assert setup.printer_files.downloaded == []


async def test_a_failed_download_names_its_cause():
    cause = RuntimeError("printer off")
    setup = Setup(printer_files=FakePrinterFiles(error=cause))
    with pytest.raises(FileDownloadFailedError) as raised:
        await setup.service.import_printer_file(await setup.project(), "box.3mf", None)
    assert raised.value.cause is cause


async def test_a_cover_from_an_address_replaces_the_stored_cover():
    setup = Setup()
    project_id = await setup.project()
    project = await setup.service.set_cover(project_id, "http://photo/x.png", None)
    assert project["cover_url"] == "http://photo/x.png"
    assert setup.uploads.cover_removals == [project_id]
    assert setup.printer_files.downloaded == []


async def test_a_cover_from_the_printer_is_stored_under_the_version_of_its_contents():
    contents = b"png-bytes"
    setup = Setup(printer_files=FakePrinterFiles({"shot.PNG": contents}))
    project_id = await setup.project()
    project = await setup.service.set_cover(project_id, None, "shot.PNG")
    version = hashlib.sha1(contents).hexdigest()[:8]
    assert project["cover_url"] == f"/api/projects/{project_id}/cover?v={version}"
    assert setup.uploads.covers[project_id] == (f"cover_{project_id}_{version}.png", contents)


async def test_a_cover_that_is_not_an_image_is_refused_before_the_download():
    setup = Setup()
    with pytest.raises(CoverImageTypeError):
        await setup.service.set_cover(await setup.project(), None, "part.gcode")
    assert setup.printer_files.downloaded == []


async def test_a_cover_of_an_unknown_project_is_not_found():
    with pytest.raises(ProjectNotFoundError):
        await Setup().service.set_cover(99, "http://photo/x.png", None)


async def test_a_stored_cover_is_found_and_a_missing_one_is_not():
    setup = Setup(printer_files=FakePrinterFiles({"a.png": b"x"}))
    project_id = await setup.project()
    with pytest.raises(NoProjectCoverError):
        setup.service.find_cover(project_id)
    await setup.service.set_cover(project_id, None, "a.png")
    assert setup.service.find_cover(project_id).startswith(f"cover_{project_id}_")


async def test_clearing_the_cover_removes_the_stored_cover_and_the_address():
    setup = Setup()
    project_id = await setup.project()
    await setup.service.set_cover(project_id, "http://photo/x.png", None)
    await setup.service.clear_cover(project_id)
    assert (await setup.repository.get_project(project_id))["cover_url"] is None


async def test_deleting_a_file_of_another_project_is_not_found():
    setup = Setup()
    project_id, other_id = await setup.project(), await setup.project()
    added = await setup.service.add_file(other_id, "stl", "/uploads/a.stl", None)
    with pytest.raises(ProjectFileNotFoundError):
        await setup.service.delete_file(project_id, added["id"])


async def test_deleting_a_file_removes_it_from_the_disk_and_the_project():
    setup = Setup()
    project_id = await setup.project()
    added = await setup.service.upload_file(project_id, b"x", "a.stl", None)
    await setup.service.delete_file(project_id, added["id"])
    assert setup.uploads.removed == [added["filename"]]
    assert await setup.repository.get_project_file(added["id"]) is None


async def test_a_gcode_file_is_never_downloaded_from_the_disk():
    setup = Setup()
    project_id = await setup.project()
    added = await setup.service.add_file(project_id, "gcode", "part.gcode", None)
    with pytest.raises(ProjectFileNotFoundError):
        await setup.service.find_download(project_id, added["id"])


async def test_the_path_of_a_stored_file_is_given_when_it_is_on_the_disk():
    setup = Setup()
    project_id = await setup.project()
    added = await setup.service.upload_file(project_id, b"x", "a.stl", None)
    assert await setup.service.find_download(project_id, added["id"]) == added["filename"]


async def test_a_file_that_left_the_disk_is_reported_missing():
    setup = Setup()
    project_id = await setup.project()
    added = await setup.service.upload_file(project_id, b"x", "a.stl", None)
    setup.uploads.files.clear()
    with pytest.raises(ProjectFileMissingError):
        await setup.service.find_download(project_id, added["id"])


async def test_a_download_of_an_unknown_file_is_not_found():
    with pytest.raises(ProjectFileNotFoundError):
        await Setup().service.find_download(1, 99)


async def test_a_link_is_added_and_its_page_is_read_in_the_background():
    setup = Setup()
    project_id = await setup.project()
    link = await setup.service.add_link(project_id, "https://example.com/b", "Boat")
    assert [name for name, _ in setup.spawner.spawned] == ["link enrichment"]
    await setup.spawner.spawned[0][1]
    assert setup.enriched == [(project_id, link["id"], "https://example.com/b")]


async def test_a_link_of_an_unknown_project_is_not_added():
    setup = Setup()
    with pytest.raises(ProjectNotFoundError):
        await setup.service.add_link(99, "https://example.com", None)
    assert setup.spawner.spawned == []


async def test_deleting_an_unknown_link_is_not_found():
    setup = Setup()
    with pytest.raises(ProjectLinkNotFoundError):
        await setup.service.delete_link(await setup.project(), 99)


async def test_deleting_the_link_of_the_cover_clears_the_cover():
    setup = Setup()
    project_id = await setup.project()
    link = await setup.repository.add_project_link(project_id, "https://example.com", None)
    await setup.repository.set_project_cover(project_id, "http://img/c.png", link["id"])
    await setup.service.delete_link(project_id, link["id"])
    assert (await setup.repository.get_project(project_id))["cover_url"] is None


async def test_a_linked_print_takes_its_cost_from_the_end_time_first():
    costs = FakeCostLookup(at_end_time=2.5, history=[{"filename": "part.gcode", "cost_total": 9.0}])
    setup = Setup(costs=costs)
    project_id = await setup.project()
    linked = await setup.service.link_print(project_id, "a", None)
    assert (linked["duration_s"], linked["cost_total"]) == (3600.0, 2.5)
    assert costs.asked_end_times == [("part.gcode", 1_760_000_000.0)]
    assert costs.history_limits == []
    assert setup.cache.invalidated == ["projects:list", f"project:{project_id}", "print:a"]


async def test_a_linked_print_falls_back_to_the_first_cost_of_its_file_name():
    history = [{"filename": "other.gcode", "cost_total": 1.0}, {"filename": "part.gcode", "cost_total": 4.0}]
    costs = FakeCostLookup(history=history)
    setup = Setup(costs=costs)
    linked = await setup.service.link_print(await setup.project(), "a", None)
    assert linked["cost_total"] == 4.0
    assert costs.history_limits == [500]


async def test_a_job_without_an_end_time_skips_the_end_time_lookup():
    costs = FakeCostLookup(at_end_time=2.5, history=[{"filename": "part.gcode", "cost_total": 4.0}])
    setup = Setup(costs=costs, jobs=FakeJobReader({"print_duration": 5.0, "filename": "part.gcode"}))
    linked = await setup.service.link_print(await setup.project(), "a", None)
    assert (linked["cost_total"], costs.asked_end_times) == (4.0, [])


async def test_a_job_without_a_file_name_has_no_cost():
    costs = FakeCostLookup(at_end_time=2.5, history=[{"filename": "", "cost_total": 4.0}])
    setup = Setup(costs=costs, jobs=FakeJobReader({"print_duration": 5.0, "end_time": 1.0}))
    linked = await setup.service.link_print(await setup.project(), "a", None)
    assert (linked["cost_total"], costs.asked_end_times, costs.history_limits) == (None, [], [])


async def test_a_linked_print_keeps_what_was_read_before_the_cost_store_failed():
    setup = Setup(costs=FakeCostLookup(end_time_error=RuntimeError("down")))
    linked = await setup.service.link_print(await setup.project(), "a", None)
    assert (linked["duration_s"], linked["cost_total"]) == (3600.0, None)


async def test_a_linked_print_with_an_unreadable_job_has_empty_stats():
    setup = Setup(jobs=FakeJobReader(error=RuntimeError("down")))
    linked = await setup.service.link_print(await setup.project(), "a", None)
    assert (linked["duration_s"], linked["filament_g"], linked["cost_total"]) == (None, None, None)


async def test_a_print_of_an_unknown_project_is_not_linked():
    with pytest.raises(ProjectNotFoundError):
        await Setup().service.link_print(99, "a", None)


async def test_refreshing_a_print_that_is_not_linked_is_refused():
    with pytest.raises(PrintNotLinkedError):
        await Setup().service.refresh_print_stats(1, "a")


async def test_refreshing_a_print_stores_and_returns_the_stats_read_again():
    setup = Setup(costs=FakeCostLookup(at_end_time=2.5))
    project_id = await setup.project()
    await setup.repository.add_project_print(project_id, None, "a", None, None, None)
    refreshed = await setup.service.refresh_print_stats(project_id, "a")
    assert refreshed == {"job_id": "a", "duration_s": 3600.0, "filament_g": None, "cost_total": 2.5}
    stored = (await setup.repository.get_project(project_id))["prints"][0]
    assert (stored["duration_s"], stored["cost_total"]) == (3600.0, 2.5)
    assert setup.cache.invalidated == ["projects:list", f"project:{project_id}"]


async def test_a_failed_refresh_names_its_cause_and_stores_nothing():
    cause = RuntimeError("down")
    setup = Setup(costs=FakeCostLookup(end_time_error=cause))
    project_id = await setup.project()
    await setup.repository.add_project_print(project_id, None, "a", 1.0, None, None)
    with pytest.raises(PrintReadFailedError) as raised:
        await setup.service.refresh_print_stats(project_id, "a")
    assert raised.value.cause is cause
    assert (await setup.repository.get_project(project_id))["prints"][0]["duration_s"] == 1.0


async def test_unlinking_a_print_clears_the_project_and_the_print():
    setup = Setup()
    project_id = await setup.project()
    await setup.repository.add_project_print(project_id, None, "a", None, None, None)
    await setup.service.unlink_print(project_id, "a")
    assert setup.cache.invalidated == ["projects:list", f"project:{project_id}", "print:a"]


async def test_unlinking_an_unknown_print_is_not_found():
    with pytest.raises(ProjectPrintNotFoundError):
        await Setup().service.unlink_print(1, "a")
