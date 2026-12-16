"""The one file of the spools context that the rest of the app imports besides its contracts.

The database runs the schema step of the spools; the composition root builds the repository and the print use cases and
the app includes the spool router.
"""

from app.spools.infrastructure.in_memory_spools import InMemorySpoolRepository
from app.spools.infrastructure.schema import create_spool_schema
from app.spools.infrastructure.sqlite_spools import SqliteSpoolRepository
from app.spools.interface.routes import router

__all__ = ["InMemorySpoolRepository", "SqliteSpoolRepository", "create_spool_schema", "router"]
