"""The built frontend, served by the app."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

mimetypes.add_type("application/manifest+json", ".webmanifest")

# Real files of the built frontend (PWA manifest, sw.js, icons) are served as they are, every other path gets
# index.html for client-side routing. These files must not be cached, so a new release reaches the browser.
BACKEND_PATH_PREFIXES = {"api", "stream", "mcp"}
NO_CACHE_FILES = {"sw.js", "manifest.webmanifest", "index.html"}


def is_backend_path(full_path: str) -> bool:
    first_part = full_path.split("/", 1)[0]
    return first_part in BACKEND_PATH_PREFIXES


def mount_static_site(app: FastAPI, static_directory: Path) -> None:
    if not (static_directory / "index.html").is_file():
        return
    app.mount("/assets", StaticFiles(directory=str(static_directory / "assets")), name="assets")

    async def spa(full_path: str):
        if is_backend_path(full_path):
            raise HTTPException(status_code=404)
        candidate = (static_directory / full_path).resolve()
        if candidate.is_relative_to(static_directory.resolve()) and candidate.is_file():
            headers = {"Cache-Control": "no-cache"} if candidate.name in NO_CACHE_FILES else None
            return FileResponse(candidate, headers=headers)
        return FileResponse(str(static_directory / "index.html"), headers={"Cache-Control": "no-cache"})

    app.add_api_route("/{full_path:path}", spa, methods=["GET"])
