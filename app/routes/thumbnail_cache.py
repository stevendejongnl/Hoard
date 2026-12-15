import time
from dataclasses import dataclass

_TIME_TO_LIVE_SECONDS = 3600
_MAX_ENTRIES = 500


@dataclass(frozen=True)
class CachedThumbnail:
    """What was found for a file; `image` is None when the file is known to have no thumbnail."""

    image: bytes | None


class ThumbnailCache:
    """In-memory thumbnail cache, bounded by the number of entries; the oldest entry goes first.

    A file without a thumbnail is cached too, to avoid repeated failed lookups."""

    def __init__(self, clock=time.monotonic, max_entries: int = _MAX_ENTRIES) -> None:
        self._clock = clock
        self._max_entries = max_entries
        self._entries: dict[str, tuple[float, bytes | None]] = {}

    def find(self, filename: str) -> CachedThumbnail | None:
        entry = self._entries.get(filename)
        if entry is None or entry[0] <= self._clock():
            return None
        return CachedThumbnail(entry[1])

    def store(self, filename: str, image: bytes | None) -> None:
        self._drop_expired()
        self._entries.pop(filename, None)
        self._entries[filename] = (self._clock() + _TIME_TO_LIVE_SECONDS, image)
        while len(self._entries) > self._max_entries:
            del self._entries[next(iter(self._entries))]

    def size(self) -> int:
        return len(self._entries)

    def _drop_expired(self) -> None:
        now = self._clock()
        expired = [name for name, entry in self._entries.items() if entry[0] <= now]
        for name in expired:
            del self._entries[name]

    def forget(self, filename: str) -> None:
        self._entries.pop(filename, None)

    def forget_all(self) -> None:
        self._entries.clear()


thumbnail_cache = ThumbnailCache()
