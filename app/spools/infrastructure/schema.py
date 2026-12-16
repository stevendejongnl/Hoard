"""The spool tables of the database: made, and brought up to date, when the database starts."""

import aiosqlite

from app.sqlite_helpers import add_column_if_missing


async def create_spools(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS spools (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            brand            TEXT    NOT NULL,
            material         TEXT    NOT NULL,
            color            TEXT    NOT NULL,
            color_hex        TEXT,
            cost_per_gram    REAL    NOT NULL,
            initial_weight_g REAL    NOT NULL,
            current_weight_g REAL    NOT NULL,
            notes            TEXT,
            active           INTEGER NOT NULL DEFAULT 0,
            created_at       INTEGER NOT NULL
        )
    """)
    async with connection.execute("PRAGMA table_info(spools)") as cursor:
        spool_columns = [row[1] for row in await cursor.fetchall()]
    if "tag_id" not in spool_columns:
        await connection.execute("ALTER TABLE spools ADD COLUMN tag_id TEXT")
    await connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_spools_tag_id ON spools(tag_id)")
    await keep_one_spool_loaded(connection)


async def keep_one_spool_loaded(connection: aiosqlite.Connection) -> None:
    """The printer holds one spool: of several in use, the newest stays, and the index keeps it that way."""
    await connection.execute("""
        UPDATE spools SET active = 0 WHERE active = 1 AND id != (
            SELECT id FROM spools WHERE active = 1 ORDER BY created_at DESC, id DESC LIMIT 1
        )
    """)
    await connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_spools_one_active ON spools(active) WHERE active = 1"
    )


async def create_print_spools(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_spools (
            job_id          TEXT PRIMARY KEY,
            spool_id        INTEGER REFERENCES spools(id),
            filament_used_g REAL
        )
    """)
    # awaiting_charge: the print started, its filament is not taken off the spool yet. charged_g: what was taken off.
    await add_column_if_missing(connection, "print_spools", "awaiting_charge", "INTEGER NOT NULL DEFAULT 0")
    await add_column_if_missing(connection, "print_spools", "charged_g", "REAL")


async def create_spool_schema(connection: aiosqlite.Connection) -> None:
    await create_spools(connection)
    await create_print_spools(connection)
