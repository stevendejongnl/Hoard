"""What a SQLite repository of the printing context asks of the database."""

from contextlib import AbstractAsyncContextManager
from typing import Protocol

import aiosqlite


class ConnectionSource(Protocol):
    def open_connection(self) -> AbstractAsyncContextManager[aiosqlite.Connection]: ...
