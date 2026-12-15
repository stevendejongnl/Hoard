"""Relays a camera's MJPEG stream as whole frames, newest first.

A browser draws a frame while it arrives. Over a slow link that shows half a picture. The relay cuts the
stream into frames by their Content-Length and keeps only the newest complete one for a client that is
still busy, so a slow client gets fewer frames instead of half frames.
"""

import asyncio
import re
from collections.abc import AsyncGenerator, AsyncIterator, Callable

HEADER_END = b"\r\n\r\n"
CONTENT_LENGTH = re.compile(rb"^Content-Length:\s*(\d+)\s*$", re.IGNORECASE | re.MULTILINE)
MAX_HEADER_BYTES = 8 * 1024
MAX_FRAME_BYTES = 8 * 1024 * 1024
RELAY_BOUNDARY = "frame"
RELAY_CONTENT_TYPE = f"multipart/x-mixed-replace; boundary={RELAY_BOUNDARY}"


def find_frame_length(headers: bytes) -> int:
    match = CONTENT_LENGTH.search(headers)
    if match is None:
        raise ValueError("The camera sent a frame without Content-Length")
    return int(match.group(1))


def format_part(frame: bytes) -> bytes:
    headers = b"--%b\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % (RELAY_BOUNDARY.encode(), len(frame))
    return headers + frame + b"\r\n"


class FrameBuffer:
    """The bytes received so far, from which whole frames are taken."""

    def __init__(self, max_header_bytes: int = MAX_HEADER_BYTES, max_frame_bytes: int = MAX_FRAME_BYTES) -> None:
        self._data = bytearray()
        self._max_header_bytes = max_header_bytes
        self._max_frame_bytes = max_frame_bytes

    def add(self, chunk: bytes) -> None:
        self._data += chunk

    def take_frames(self) -> list[bytes]:
        frames = []
        while (frame := self.take_frame()) is not None:
            frames.append(frame)
        return frames

    def take_frame(self) -> bytes | None:
        header_end = self._data.find(HEADER_END)
        if header_end < 0:
            self.refuse_long_header(len(self._data))
            return None
        self.refuse_long_header(header_end)
        body_start = header_end + len(HEADER_END)
        length = find_frame_length(bytes(self._data[:header_end]))
        if length > self._max_frame_bytes:
            raise ValueError("The camera sent a frame that is too large")
        body_end = body_start + length
        if len(self._data) < body_end:
            return None
        frame = bytes(self._data[body_start:body_end])
        del self._data[:body_end]
        return frame

    def refuse_long_header(self, header_length: int) -> None:
        if header_length > self._max_header_bytes:
            raise ValueError("The camera sent a header that is too long")


class LatestFrame:
    """Holds the newest frame that was not taken yet; an older one that was not taken is replaced."""

    def __init__(self) -> None:
        self._frame: bytes | None = None
        self._is_finished = False
        self._changed = asyncio.Event()

    def publish(self, frame: bytes) -> None:
        self._frame = frame
        self._changed.set()

    def finish(self) -> None:
        self._is_finished = True
        self._changed.set()

    async def take(self) -> bytes | None:
        """The newest frame, or None when the stream has ended and nothing is left."""
        while self._frame is None and not self._is_finished:
            self._changed.clear()
            await self._changed.wait()
        frame, self._frame = self._frame, None
        return frame


async def read_frames(chunks: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    buffer = FrameBuffer()
    async for chunk in chunks:
        buffer.add(chunk)
        for frame in buffer.take_frames():
            yield frame


async def publish_frames(
    chunks: AsyncIterator[bytes], latest: LatestFrame, on_frame: Callable[[], None] = lambda: None
) -> None:
    try:
        async for frame in read_frames(chunks):
            on_frame()
            latest.publish(frame)
    finally:
        latest.finish()


async def relay_latest_frames(
    chunks: AsyncIterator[bytes], on_frame: Callable[[], None] = lambda: None
) -> AsyncGenerator[bytes, None]:
    """on_frame is called for every frame the camera sends, also for the ones a slow client does not get."""
    latest = LatestFrame()
    publisher = asyncio.create_task(publish_frames(chunks, latest, on_frame))
    try:
        while (frame := await latest.take()) is not None:
            yield format_part(frame)
        await publisher
    finally:
        publisher.cancel()
        await asyncio.gather(publisher, return_exceptions=True)
