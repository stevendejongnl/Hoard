from app.db import Database
from app.spools.composition import SqliteSpoolRepository
from tests.database_registry import create_initialised_database


async def create_database(tmp_path, name: str) -> Database:
    database = await create_initialised_database(str(tmp_path / name))
    return database


async def test_get_project_returns_none_for_unknown_id(tmp_path):
    database = await create_database(tmp_path, "unknown.db")
    assert await database.get_project(99) is None


async def test_get_project_combines_totals_files_links_and_prints(tmp_path):
    database = await create_database(tmp_path, "full.db")
    project = await database.create_project("Benchy")
    first_file = await database.add_project_file(project["id"], "gcode", "a.gcode", "first")
    second_file = await database.add_project_file(project["id"], "stl", "a.stl", None)
    await database.add_project_print(project["id"], first_file["id"], "job1", 100.0, 10.0, 1.0)
    await database.add_project_print(project["id"], first_file["id"], "job2", 300.0, 30.0, 3.0)
    await database.add_project_print(project["id"], None, "job3", 50.0, 5.0, 0.5)
    valid_link = await database.add_project_link(project["id"], "https://example.com/a", "valid")
    broken_link = await database.add_project_link(project["id"], "https://example.com/b", "broken")
    await database.add_project_link(project["id"], "https://example.com/c", "plain")
    await database.set_link_meta(valid_link["id"], '{"title": "A"}')
    await database.set_link_meta(broken_link["id"], "not json")

    result = await database.get_project(project["id"])

    assert result is not None
    assert result["name"] == "Benchy"
    assert result["print_count"] == 3
    assert result["total_duration_s"] == 450.0
    assert result["avg_duration_s"] == 150.0
    assert result["max_duration_s"] == 300.0
    assert result["total_cost"] == 4.5
    assert result["avg_cost"] == 1.5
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
    assert result["files"][1]["print_count"] == 0
    assert result["files"][1]["total_duration_s"] is None
    assert [link["meta"] for link in result["links"]] == [{"title": "A"}, None, None]
    assert [print_row["job_id"] for print_row in result["prints"]] == ["job1", "job2", "job3"]
    assert set(result) >= {"cover_url", "cover_link_id", "notes", "created_at", "files", "links", "prints"}


async def test_update_project_without_changes_returns_the_project_unchanged(tmp_path):
    database = await create_database(tmp_path, "empty-update.db")
    project = await database.create_project("Benchy")

    result = await database.update_project(project["id"], {})

    assert result is not None
    assert result["name"] == "Benchy"


async def test_update_spool_without_changes_returns_the_spool_unchanged(tmp_path):
    database = await create_database(tmp_path, "empty-spool-update.db")
    spool = await SqliteSpoolRepository(database).create_spool(
        {
            "brand": "Prusa",
            "material": "PLA",
            "color": "Red",
            "color_hex": None,
            "notes": None,
            "cost_per_gram": 0.025,
            "initial_weight_g": 1000.0,
            "current_weight_g": 1000.0,
        }
    )

    result = await SqliteSpoolRepository(database).update_spool(spool["id"], {})

    assert result is not None
    assert result["brand"] == "Prusa"
