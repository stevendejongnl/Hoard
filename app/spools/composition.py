"""The one file of the spools context that the rest of the app imports besides its contracts.

The database mixes in the spool queries and creates the spool tables; the app includes the spool router.
"""

from app.spools.infrastructure.sqlite_spools import SqliteSpoolQueries, create_spool_tables
from app.spools.interface.routes import router

__all__ = ["SqliteSpoolQueries", "create_spool_tables", "router"]
