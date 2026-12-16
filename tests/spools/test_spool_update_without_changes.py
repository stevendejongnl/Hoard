from app.spools.composition import SqliteSpoolRepository
from tests.database_registry import create_initialised_database


async def test_update_spool_without_changes_returns_the_spool_unchanged(tmp_path):
    database = await create_initialised_database(str(tmp_path / "empty-spool-update.db"))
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
