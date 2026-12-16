"""The requests to the printer whose failures are told in the words of the printing context."""

from collections.abc import Callable

import httpx

from app.printing.application.ports import PrinterFiles
from app.printing.domain.printer_failures import FileDownloadFailedError, PrinterFileMissingError
from app.printing.domain.thumbnail import Thumbnail, ThumbnailReadFailedError


async def read_file_start(printer: PrinterFiles, filename: str) -> bytes:
    try:
        return await printer.download_file_partial(filename)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise PrinterFileMissingError(filename) from exc
        raise FileDownloadFailedError(exc) from exc


class MoonrakerThumbnailFiles:
    def __init__(self, create_client: Callable[[], httpx.AsyncClient], base_url: str) -> None:
        self.create_client = create_client
        self.base_url = base_url

    async def download(self, relative_path: str) -> Thumbnail | None:
        """The thumbnail file of the printer; Moonraker versions differ on the `gcodes/` prefix, so both are tried.

        None when the printer answered that there is no such file; ThumbnailReadFailedError when it could not be
        reached."""
        unreachable = False
        async with self.create_client() as client:
            for url in (
                f"{self.base_url}/server/files/gcodes/{relative_path}",
                f"{self.base_url}/server/files/{relative_path}",
            ):
                try:
                    response = await client.get(url, timeout=10)
                except Exception:
                    unreachable = True
                    continue
                if response.status_code == 200:
                    return Thumbnail(response.content, response.headers.get("content-type", "image/png"))
        if unreachable:
            raise ThumbnailReadFailedError("The printer did not answer")
        return None
