"""The one file of the projects context that the rest of the app imports besides its contracts.

The database runs the schema step of the projects; the composition root builds the repository.
"""

from app.projects.infrastructure.in_memory_projects import InMemoryProjectRepository
from app.projects.infrastructure.schema import create_project_schema
from app.projects.infrastructure.sqlite_projects import SqliteProjectRepository

__all__ = ["InMemoryProjectRepository", "SqliteProjectRepository", "create_project_schema"]
