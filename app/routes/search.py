import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from app.platform.moonraker.client import MoonrakerClient
from app.projects.contracts import ProjectRepository
from app.routes.dependencies import Moonraker, ProjectStore, SpoolStore
from app.spools.contracts import SpoolRepository

router = APIRouter(prefix="/api/search", tags=["search"])


log = logging.getLogger(__name__)

RESULT_LIMIT = 10
_SCOPE_LETTERS = {"h", "s", "p"}


def _parse_scopes(scope: str) -> set[str]:
    return {item.strip() for item in scope.split(",")} if scope != "all" else set(_SCOPE_LETTERS)


def _match_history(result: dict[str, Any], query: str) -> list[dict[str, Any]]:
    jobs = [job for job in result.get("jobs", []) if job.get("status") == "completed" and "job_id" in job]
    matched = [
        {
            "job_id": job["job_id"],
            "filename": job.get("filename", ""),
            "time": job.get("end_time"),
            "duration_s": job.get("print_duration", 0),
        }
        for job in jobs
        if query in job.get("filename", "").lower()
    ]
    return matched[:RESULT_LIMIT]


async def _search_history(moonraker: MoonrakerClient, query: str) -> list[dict[str, Any]]:
    """Completed prints whose file name contains the query. A printer that fails raises."""
    return _match_history(await moonraker.get("/server/history/list", limit=500, order="desc"), query)


async def _search_spools(spools: SpoolRepository, query: str) -> list[dict[str, Any]]:
    return await spools.search_spools(query, RESULT_LIMIT)


async def _search_projects(projects: ProjectRepository, query: str) -> list[dict[str, Any]]:
    return await projects.search_projects(query, RESULT_LIMIT)


async def _read_history(moonraker: MoonrakerClient, query: str) -> tuple[list[dict[str, Any]], bool]:
    """The matching prints, and whether the printer could not give its history."""
    try:
        return await _search_history(moonraker, query), False
    except Exception as exc:
        log.warning("The search could not read the print history: %s", exc)
        return [], True


class SearchResults(BaseModel):
    history: list[dict[str, Any]] = []
    spools: list[dict[str, Any]] = []
    projects: list[dict[str, Any]] = []
    history_unavailable: bool = False


@router.get("")
async def search(
    moonraker: Moonraker, projects: ProjectStore, spools: SpoolStore, q: str = "", scope: str = "all"
) -> SearchResults:
    """Search across history, spools and projects.

    scope: comma-separated list of 'h', 's', 'p' or 'all'.
    history_unavailable is true when the history was searched and the printer could not give it.
    """
    query = q.strip().lower()
    scopes = _parse_scopes(scope)
    results = SearchResults()
    if not query:
        return results
    if "h" in scopes:
        results.history, results.history_unavailable = await _read_history(moonraker, query)
    if "s" in scopes:
        results.spools = await _search_spools(spools, query)
    if "p" in scopes:
        results.projects = await _search_projects(projects, query)
    return results
