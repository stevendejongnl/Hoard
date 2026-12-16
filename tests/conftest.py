from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.bootstrap.services import install_services
from app.db import Database
from app.main import app
from app.printing.composition import SqlitePrintJobRepository, SqlitePrintPhotoRepository
from app.projects.composition import SqliteProjectRepository
from app.routes.dependencies import provide_printer_power, provide_uploads_directory
from app.spools.composition import SqliteSpoolRepository
from tests.database_registry import close_created_databases, create_initialised_database, track_database
from tests.route_fakes import FakePrinterPower, ProviderOverrides, override_provider
from tests.settings_fakes import isolated_settings


@pytest.fixture(scope="session", autouse=True)
def isolated_shared_app(tmp_path_factory: pytest.TempPathFactory) -> None:
    """The app is built on import from the env file of the developer: give it isolated settings before any test."""
    database_path = str(tmp_path_factory.mktemp("shared_app") / "shared.db")
    shared = track_database(Database(database_path))
    install_services(app, shared, isolated_settings(database_path=database_path))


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
async def database(tmp_path) -> Database:
    """A database on its own file, and the one the app of the test uses."""
    created = await create_initialised_database(str(tmp_path / "test.db"))
    install_services(app, created, isolated_settings(database_path=str(tmp_path / "test.db")))
    return created


@pytest_asyncio.fixture
async def client(database, provider_overrides, uploads_directory, printer_power):
    override_provider(provider_overrides, provide_uploads_directory, uploads_directory)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture(autouse=True)
async def close_databases_of_the_test():
    """Closes every Database the test made, so no connection outlives its test."""
    yield
    await close_created_databases()


@pytest.fixture
def project_repository(database: Database) -> SqliteProjectRepository:
    """The projects in the SQLite file of the database of the test."""
    return SqliteProjectRepository(database)


@pytest.fixture
def spool_repository(database: Database) -> SqliteSpoolRepository:
    """The spools in the SQLite file of the database of the test."""
    return SqliteSpoolRepository(database)


@pytest.fixture
def print_job_repository(database: Database) -> SqlitePrintJobRepository:
    """The print jobs in the SQLite file of the database of the test."""
    return SqlitePrintJobRepository(database)


@pytest.fixture
def print_photo_repository(database: Database) -> SqlitePrintPhotoRepository:
    """The print photos in the SQLite file of the database of the test."""
    return SqlitePrintPhotoRepository(database)
