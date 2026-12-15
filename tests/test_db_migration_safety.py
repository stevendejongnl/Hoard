import sqlite3

import aiosqlite
import pytest

from app.db import Database
from tests.database_registry import create_initialised_database
from tests.test_db_schema import create_old_database


class ObservedConnection:
    """Wraps a real connection, records every statement and can fail the statement that adds a column to project_links."""

    def __init__(self, inner, statements: list[str], failure: Exception | None) -> None:
        self.inner = inner
        self.statements = statements
        self.failure = failure
        self.connection = None

    async def __aenter__(self):
        self.connection = await self.inner.__aenter__()
        return self

    async def __aexit__(self, *exception_details):
        return await self.inner.__aexit__(*exception_details)

    def execute(self, sql, *arguments):
        self.statements.append(sql)
        if self.failure and "ALTER TABLE project_links ADD COLUMN" in sql:
            raise self.failure
        return self.connection.execute(sql, *arguments)

    def __getattr__(self, name):
        return getattr(self.connection, name)


class ObservingConnect:
    def __init__(self, failure: Exception | None = None) -> None:
        self.statements: list[str] = []
        self.failure = failure

    def __call__(self, path, **options):
        return ObservedConnection(aiosqlite.connect(path, **options), self.statements, self.failure)


async def test_a_locked_database_stops_the_startup_instead_of_skipping_the_migration(tmp_path):
    connect = ObservingConnect(failure=sqlite3.OperationalError("database is locked"))
    database = Database(str(tmp_path / "locked.db"), connect=connect)

    with pytest.raises(sqlite3.OperationalError, match="locked"):
        await database.initialise()


async def test_a_fresh_database_does_not_rebuild_the_project_files_table(tmp_path):
    connect = ObservingConnect()
    await create_initialised_database(str(tmp_path / "fresh.db"), connect=connect)

    assert not [statement for statement in connect.statements if "project_files_new" in statement]


async def test_a_leftover_rebuild_table_does_not_break_the_next_startup(tmp_path):
    path = str(tmp_path / "leftover.db")
    create_old_database(path)
    leftover = sqlite3.connect(path)
    leftover.execute("CREATE TABLE project_files_new (id INTEGER)")
    leftover.commit()
    leftover.close()

    await Database(path).initialise()

    check = sqlite3.connect(path)
    try:
        assert check.execute("SELECT count(*) FROM project_files").fetchone() == (2,)
    finally:
        check.close()
