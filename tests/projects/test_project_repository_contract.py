"""One contract for every project repository: the in-memory one and the SQLite one must answer the same way."""

import pytest_asyncio

from app.projects.contracts import ProjectRepository
from app.projects.infrastructure.in_memory_projects import InMemoryProjectRepository
from app.projects.infrastructure.sqlite_projects import SqliteProjectRepository
from tests.database_registry import create_initialised_database


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def repository(request, tmp_path) -> ProjectRepository:
    if request.param == "in_memory":
        return InMemoryProjectRepository(now=lambda: 1_700_000_000)
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return SqliteProjectRepository(database)


async def linked_print(repository: ProjectRepository, project_id: int, job_id: str, *stats: float | None) -> None:
    await repository.add_project_print(project_id, None, job_id, *stats)


async def test_a_created_project_starts_empty(repository):
    project = await repository.create_project("Benchy")

    assert isinstance(project["created_at"], int)
    assert project == {
        "id": project["id"],
        "name": "Benchy",
        "notes": None,
        "created_at": project["created_at"],
        "print_count": 0,
        "total_duration_s": None,
        "total_cost": None,
        "total_filament_g": None,
        "files": [],
        "links": [],
        "prints": [],
        "cover_url": None,
        "cover_link_id": None,
    }


async def test_a_project_that_does_not_exist_is_not_found(repository):
    assert await repository.get_project(99) is None


async def test_a_project_combines_totals_files_links_and_prints(repository):
    project = await repository.create_project("Benchy")
    first_file = await repository.add_project_file(project["id"], "gcode", "a.gcode", "first")
    second_file = await repository.add_project_file(project["id"], "stl", "a.stl", None)
    await repository.add_project_print(project["id"], first_file["id"], "job1", 100.0, 10.0, 1.0)
    await repository.add_project_print(project["id"], first_file["id"], "job2", 300.0, 30.0, 3.0)
    await repository.add_project_print(project["id"], None, "job3", 50.0, 5.0, 0.5)
    valid_link = await repository.add_project_link(project["id"], "https://example.com/a", "valid")
    await repository.add_project_link(project["id"], "https://example.com/c", "plain")
    await repository.set_link_meta(valid_link["id"], {"title": "A"})

    result = await repository.get_project(project["id"])

    assert result is not None
    assert (result["print_count"], result["total_duration_s"], result["avg_duration_s"]) == (3, 450.0, 150.0)
    assert (result["max_duration_s"], result["total_cost"], result["avg_cost"]) == (300.0, 4.5, 1.5)
    assert result["total_filament_g"] == 45.0
    assert [file["id"] for file in result["files"]] == [first_file["id"], second_file["id"]]
    assert result["files"][0] == {
        "id": first_file["id"],
        "project_id": project["id"],
        "type": "gcode",
        "filename": "a.gcode",
        "label": "first",
        "print_count": 2,
        "total_duration_s": 400.0,
        "total_cost": 4.0,
        "total_filament_g": 40.0,
    }
    assert (result["files"][1]["print_count"], result["files"][1]["total_duration_s"]) == (0, None)
    assert [link["meta"] for link in result["links"]] == [{"title": "A"}, None]
    assert [row["job_id"] for row in result["prints"]] == ["job1", "job2", "job3"]


async def test_projects_are_listed_by_their_last_print_then_by_their_age(repository):
    old = await repository.create_project("Old")
    await repository.create_project("Idle")
    busy = await repository.create_project("Busy")
    await linked_print(repository, old["id"], "job1", 1.0, 1.0, 1.0)
    await linked_print(repository, busy["id"], "job9", 1.0, 1.0, 1.0)

    listed = await repository.list_projects()

    assert [project["name"] for project in listed] == ["Busy", "Old", "Idle"]
    assert listed[0]["last_job_id"] == "job9"
    assert listed[2]["last_job_id"] is None
    assert listed[2]["print_count"] == 0


async def test_the_search_ignores_case_finds_notes_and_treats_wildcards_as_text(repository):
    bracket = await repository.create_project("Bracket holder")
    plain = await repository.create_project("Plain")
    await repository.update_project(plain["id"], {"notes": "needs a Gasket"})
    await repository.create_project("100% infill test")

    assert [found["id"] for found in await repository.search_projects("BRACKET", 10)] == [bracket["id"]]
    assert [found["id"] for found in await repository.search_projects("gasket", 10)] == [plain["id"]]
    assert [found["name"] for found in await repository.search_projects("%", 10)] == ["100% infill test"]


async def test_the_search_stops_at_its_limit(repository):
    for number in range(12):
        await repository.create_project(f"Part {number}")

    assert len(await repository.search_projects("part", 10)) == 10


async def test_an_update_changes_the_given_fields_and_without_changes_returns_the_project(repository):
    project = await repository.create_project("Benchy")

    unchanged = await repository.update_project(project["id"], {})
    renamed = await repository.update_project(project["id"], {"name": "Boat", "notes": "# Hello"})
    cleared = await repository.update_project(project["id"], {"notes": None})

    assert unchanged is not None and unchanged["name"] == "Benchy"
    assert renamed is not None and (renamed["name"], renamed["notes"]) == ("Boat", "# Hello")
    assert cleared is not None and (cleared["name"], cleared["notes"]) == ("Boat", None)
    assert await repository.update_project(99, {"name": "x"}) is None


async def test_deleting_a_project_removes_its_files_links_and_prints(repository):
    project = await repository.create_project("Benchy")
    file = await repository.add_project_file(project["id"], "gcode", "a.gcode", None)
    await repository.add_project_link(project["id"], "https://example.com/a", None)
    await linked_print(repository, project["id"], "job1", 1.0, 1.0, 1.0)

    await repository.delete_project(project["id"])

    assert await repository.get_project(project["id"]) is None
    assert await repository.get_project_file(file["id"]) is None
    assert await repository.is_print_linked_to_project(project["id"], "job1") is False
    assert await repository.list_unenriched_links() == []


async def test_a_file_is_found_by_its_id_and_deleting_it_keeps_the_prints_made_from_it(repository):
    project = await repository.create_project("Benchy")
    file = await repository.add_project_file(project["id"], "stl", "a.stl", "label")
    await repository.add_project_print(project["id"], file["id"], "job1", 1.0, 1.0, 1.0)

    assert await repository.get_project_file(file["id"]) == file
    await repository.delete_project_file(file["id"])

    assert await repository.get_project_file(file["id"]) is None
    stored = await repository.get_project(project["id"])
    assert stored is not None
    assert [(row["job_id"], row["project_file_id"]) for row in stored["prints"]] == [("job1", None)]


async def test_a_link_is_deleted_only_from_its_own_project(repository):
    first = await repository.create_project("First")
    second = await repository.create_project("Second")
    link = await repository.add_project_link(first["id"], "https://example.com/a", "a")

    assert link["url"] == "https://example.com/a" and link["project_id"] == first["id"]
    assert await repository.delete_project_link(second["id"], link["id"]) is False
    assert await repository.delete_project_link(first["id"], link["id"]) is True
    assert await repository.delete_project_link(first["id"], link["id"]) is False


async def test_the_links_without_metadata_are_listed_until_they_get_some(repository):
    project = await repository.create_project("Benchy")
    first = await repository.add_project_link(project["id"], "https://example.com/a", None)
    second = await repository.add_project_link(project["id"], "https://example.com/b", None)

    await repository.set_link_meta(first["id"], {"title": "A"})

    assert [link["id"] for link in await repository.list_unenriched_links()] == [second["id"]]


async def test_the_cover_is_set_and_cleared(repository):
    project = await repository.create_project("Benchy")

    await repository.set_project_cover(project["id"], "/api/photos/a.jpg", 5)
    covered = await repository.get_project(project["id"])
    await repository.set_project_cover(project["id"], None, None)
    cleared = await repository.get_project(project["id"])

    assert covered is not None and (covered["cover_url"], covered["cover_link_id"]) == ("/api/photos/a.jpg", 5)
    assert cleared is not None and (cleared["cover_url"], cleared["cover_link_id"]) == (None, None)


async def test_linking_a_print_twice_replaces_its_stats(repository):
    project = await repository.create_project("Benchy")

    first = await repository.add_project_print(project["id"], None, "job1", 1.0, 2.0, 3.0)
    second = await repository.add_project_print(project["id"], None, "job1", 10.0, 20.0, 30.0)

    assert second["id"] == first["id"]
    assert (second["project_id"], second["job_id"], second["project_file_id"]) == (project["id"], "job1", None)
    assert (second["duration_s"], second["filament_g"], second["cost_total"]) == (10.0, 20.0, 30.0)
    stored = await repository.get_project(project["id"])
    assert stored is not None and stored["print_count"] == 1


async def test_a_print_is_linked_only_to_the_project_it_was_added_to(repository):
    first = await repository.create_project("First")
    second = await repository.create_project("Second")
    await linked_print(repository, first["id"], "job1", 1.0, 1.0, 1.0)

    assert await repository.is_print_linked_to_project(first["id"], "job1") is True
    assert await repository.is_print_linked_to_project(second["id"], "job1") is False
    assert await repository.is_print_linked_to_project(first["id"], "job2") is False


async def test_the_stats_of_a_linked_print_are_replaced_in_its_own_project_only(repository):
    project = await repository.create_project("Lamp")
    other = await repository.create_project("Other")
    await linked_print(repository, project["id"], "job1", 1.0, 1.0, 1.0)
    await linked_print(repository, other["id"], "job1", 5.0, 5.0, 5.0)

    await repository.update_project_print_stats(project["id"], "job1", 10.0, 20.0, 30.0)

    stored = await repository.get_project(project["id"])
    untouched = await repository.get_project(other["id"])
    assert stored is not None and untouched is not None
    assert [(row["duration_s"], row["filament_g"], row["cost_total"]) for row in stored["prints"]] == [
        (10.0, 20.0, 30.0)
    ]
    assert [(row["duration_s"], row["filament_g"], row["cost_total"]) for row in untouched["prints"]] == [
        (5.0, 5.0, 5.0)
    ]


async def test_the_stats_of_a_job_are_refreshed_in_every_project_that_holds_it(repository):
    project = await repository.create_project("Lamp")
    other = await repository.create_project("Other")
    await linked_print(repository, project["id"], "job1", 1.0, 1.0, 1.0)
    await linked_print(repository, other["id"], "job1", 5.0, 5.0, 5.0)
    await linked_print(repository, other["id"], "job2", 7.0, 7.0, 7.0)

    await repository.refresh_project_prints_stats("job1", 2.0, 3.0, 4.0)

    refreshed = await repository.get_project(other["id"])
    assert refreshed is not None
    assert [(row["job_id"], row["duration_s"], row["cost_total"]) for row in refreshed["prints"]] == [
        ("job1", 2.0, 4.0),
        ("job2", 7.0, 7.0),
    ]


async def test_a_print_is_unlinked_only_from_its_own_project(repository):
    first = await repository.create_project("First")
    second = await repository.create_project("Second")
    await linked_print(repository, first["id"], "job1", 1.0, 1.0, 1.0)

    assert await repository.delete_project_print(second["id"], "job1") is False
    assert await repository.delete_project_print(first["id"], "job1") is True
    assert await repository.delete_project_print(first["id"], "job1") is False


async def test_the_project_of_a_job_is_the_first_one_that_holds_it(repository):
    first = await repository.create_project("First")
    second = await repository.create_project("Second")
    await linked_print(repository, first["id"], "job1", 1.0, 1.0, 1.0)
    await linked_print(repository, second["id"], "job1", 1.0, 1.0, 1.0)

    assert await repository.get_project_for_job("job1") == {"id": first["id"], "name": "First"}
    assert await repository.get_project_for_job("job2") is None
