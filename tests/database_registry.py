"""Every Database that a test makes is closed when the test ends: the registry keeps them until then."""

from app.db import Database

created_databases: list[Database] = []


def track_database(database: Database) -> Database:
    created_databases.append(database)
    return database


async def create_initialised_database(path: str, **options) -> Database:
    database = track_database(Database(path, **options))
    await database.initialise()
    return database


async def close_created_databases() -> None:
    while created_databases:
        await created_databases.pop().close()
