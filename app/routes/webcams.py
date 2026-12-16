from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import aclosing, contextmanager
from functools import partial

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from app.mjpeg_relay import RELAY_CONTENT_TYPE, relay_latest_frames
from app.platform.moonraker.circuit_breaker import CONNECT_TIMEOUT_SECONDS
from app.platform.moonraker.client import MoonrakerClient
from app.routes.dependencies import FrameRatesControl, Moonraker, PrinterClientFactory

router = APIRouter(prefix="/api/webcams", tags=["webcams"])


@contextmanager
def _translate_webcam_errors() -> Iterator[None]:
    """A printer or a camera that fails is a 502."""
    try:
        yield
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc


async def _resolved_cams(moonraker: MoonrakerClient) -> list[dict]:
    data = await moonraker.get("/server/webcams/list")
    cams = data.get("webcams", [])
    base = moonraker.base_url
    for cam in cams:
        for field in ("stream_url", "snapshot_url"):
            url = cam.get(field, "")
            if url.startswith("/"):
                cam[field] = base + url
    return cams


async def _find_webcam_url(moonraker: MoonrakerClient, index: int, field: str, missing_message: str) -> str:
    cams = await _resolved_cams(moonraker)
    if not 0 <= index < len(cams):
        raise HTTPException(404, "Webcam not found")
    url = cams[index].get(field, "")
    if not url:
        raise HTTPException(404, missing_message)
    return url


def _proxy_paths(index: int) -> dict[str, str]:
    """Same-origin paths in place of the direct Moonraker URLs; the browser then never meets mixed content."""
    return {"snapshot_url": f"/api/webcams/{index}/snapshot", "stream_url": f"/api/webcams/{index}/stream"}


def _show_measured_rate(frame_rates: FrameRatesControl, index: int) -> float | None:
    measured = frame_rates.measured(index)
    return None if measured is None else round(measured, 1)


@router.get("")
async def list_webcams(moonraker: Moonraker, frame_rates: FrameRatesControl):
    """The cameras with the frame rate that was measured while a stream was open; null when none was."""
    with _translate_webcam_errors():
        cams = await _resolved_cams(moonraker)
        return [
            {**cam, **_proxy_paths(index), "measured_fps": _show_measured_rate(frame_rates, index)}
            for index, cam in enumerate(cams)
        ]


@router.get("/{index}/snapshot")
async def proxy_snapshot(index: int, moonraker: Moonraker, create_client: PrinterClientFactory):
    with _translate_webcam_errors():
        url = await _find_webcam_url(moonraker, index, "snapshot_url", "No snapshot URL configured for this webcam")
        async with create_client() as client:
            response = await client.get(url, timeout=10)
            response.raise_for_status()
        return Response(
            content=response.content,
            media_type=response.headers.get("content-type", "image/jpeg"),
            headers={"Cache-Control": "no-store"},
        )


async def _relay_stream(
    client: httpx.AsyncClient, upstream: httpx.Response, request: Request, on_frame: Callable[[], None]
) -> AsyncIterator[bytes]:
    try:
        # Whole frames, newest first: a slow client drops frames instead of seeing half of one.
        async with aclosing(relay_latest_frames(upstream.aiter_bytes(4096), on_frame)) as parts:
            async for part in parts:
                if await request.is_disconnected():
                    break
                yield part
    finally:
        await upstream.aclose()
        await client.aclose()


async def _open_upstream(client: httpx.AsyncClient, url: str) -> httpx.Response:
    """The open stream of the camera; the client is closed again when that fails."""
    try:
        upstream = await client.send(client.build_request("GET", url), stream=True)
        if upstream.is_error:
            await upstream.aclose()
            upstream.raise_for_status()
    except BaseException:
        await client.aclose()
        raise
    return upstream


@router.get("/{index}/stream")
async def proxy_stream(
    index: int,
    request: Request,
    moonraker: Moonraker,
    create_client: PrinterClientFactory,
    frame_rates: FrameRatesControl,
):
    with _translate_webcam_errors():
        url = await _find_webcam_url(moonraker, index, "stream_url", "No stream URL configured for this webcam")
        client = create_client(timeout=httpx.Timeout(None, connect=CONNECT_TIMEOUT_SECONDS))
        upstream = await _open_upstream(client, url)
        on_frame = partial(frame_rates.note_frame, index)
        return StreamingResponse(_relay_stream(client, upstream, request, on_frame), media_type=RELAY_CONTENT_TYPE)
