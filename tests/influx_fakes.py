from datetime import UTC, datetime
from typing import Any


class FakeRecord:
    def __init__(self, values: dict[str, Any], moment: datetime | None = None) -> None:
        self.values = values
        self.moment = moment or datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

    def get_time(self) -> datetime:
        return self.moment

    def get_value(self) -> Any:
        return self.values["_value"]


class FakeTable:
    def __init__(self, records: list[FakeRecord]) -> None:
        self.records = records


class RecordingWriteApi:
    def __init__(self) -> None:
        self.writes: list[dict[str, Any]] = []

    def write(self, **keywords: Any) -> None:
        self.writes.append(keywords)


class RecordingDeleteApi:
    def __init__(self) -> None:
        self.deletes: list[tuple[datetime, datetime, str, dict[str, Any]]] = []

    def delete(self, start: datetime, stop: datetime, predicate: str, **keywords: Any) -> None:
        self.deletes.append((start, stop, predicate, keywords))


class RecordingQueryApi:
    def __init__(self, records: list[FakeRecord] | None = None) -> None:
        self.tables = [FakeTable(records)] if records else []
        self.flux = ""

    def query(self, flux: str, org: str | None = None) -> list[FakeTable]:
        self.flux = flux
        return self.tables


class FakeInfluxConnection:
    def __init__(
        self,
        query_api: RecordingQueryApi | None = None,
        write_api: RecordingWriteApi | None = None,
        delete_api: RecordingDeleteApi | None = None,
    ) -> None:
        self.query = query_api or RecordingQueryApi()
        self.write = write_api or RecordingWriteApi()
        self.delete = delete_api or RecordingDeleteApi()

    def write_api(self, write_options: Any = None) -> RecordingWriteApi:
        return self.write

    def query_api(self) -> RecordingQueryApi:
        return self.query

    def delete_api(self) -> RecordingDeleteApi:
        return self.delete
