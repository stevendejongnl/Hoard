"""The webcam of the printer, as Moonraker lists it."""

from collections.abc import Callable
from typing import Any


class MoonrakerWebcam:
    def __init__(self, moonraker: Any, http_client_factory: Callable[[], Any] | None = None) -> None:
        self.moonraker = moonraker
        self.http_client_factory = http_client_factory

    async def read_snapshot_url(self) -> str:
        data = await self.moonraker.get("/server/webcams/list")
        webcams = data.get("webcams", [])
        if not webcams:
            return ""
        snapshot_url: str = webcams[0].get("snapshot_url", "")
        # Resolve relative URLs to Moonraker base
        if snapshot_url.startswith("/"):
            return self.moonraker.base_url + snapshot_url
        return snapshot_url

    def open_printer_client(self) -> Any:
        """The HTTP client for the printer's host: the injected one, or the guarded client of Moonraker."""
        return (self.http_client_factory or self.moonraker.http_client)()

    async def download_snapshot(self, snapshot_url: str) -> bytes:
        async with self.open_printer_client() as client:
            response = await client.get(snapshot_url, timeout=10)
            response.raise_for_status()
            return response.content
