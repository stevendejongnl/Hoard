from pathlib import Path

import aiosqlite
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app import db
from app.db import Database
from app.main import app
from app.routes.dependencies import provide_printer_power, provide_uploads_directory
from tests.route_fakes import FakePrinterPower, ProviderOverrides, override_provider


@pytest.fixture
def provider_overrides():
    """The overrides on the app of one test: they are taken away when the test ends."""
    overrides = ProviderOverrides()
    yield overrides
    overrides.undo()


@pytest.fixture
def uploads_directory(tmp_path: Path) -> Path:
    return tmp_path / "uploads"


@pytest.fixture
def printer_power(provider_overrides):
    """The printer's power, as a fake: no test shuts down or restarts a real printer."""
    fake = FakePrinterPower()
    override_provider(provider_overrides, provide_printer_power, fake)
    return fake


@pytest_asyncio.fixture
async def client(tmp_path, provider_overrides, uploads_directory, printer_power):
    path = str(tmp_path / "test.db")
    database = Database(path)
    await database.initialise()
    app.state.database = database
    # Modules that still wire the module singleton at import time read the same file.
    db.default_database.point_at(path, aiosqlite.connect)
    override_provider(provider_overrides, provide_uploads_directory, uploads_directory)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
