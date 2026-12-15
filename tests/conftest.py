from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app import db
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
    await db.init_db(str(tmp_path / "test.db"))
    override_provider(provider_overrides, provide_uploads_directory, uploads_directory)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
