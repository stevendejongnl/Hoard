from datetime import UTC, datetime
from typing import Any

from app.influx import InfluxClient
from tests.influx_fakes import FakeInfluxConnection, FakeRecord, RecordingQueryApi, RecordingWriteApi
from tests.settings_fakes import isolated_settings


def create_client() -> tuple[InfluxClient, RecordingWriteApi]:
    write_api = RecordingWriteApi()
    return InfluxClient(isolated_settings(), connection=FakeInfluxConnection(write_api=write_api)), write_api


PRINT: dict[str, Any] = {
    "timestamp": datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
    "filename": "my part,v2=final.gcode",
    "spool_id": 7,
    "material": "PLA",
    "duration_s": 3600.0,
    "filament_g": 10.0,
    "avg_watts": 500.0,
    "avg_eur_per_kwh": 0.3,
    "cost_electricity": 0.15,
    "cost_filament": 0.2,
    "cost_total": 0.35,
    "job_id": "abc",
}

FIELDS = (
    "duration_s=3600.0,filament_g=10.0,avg_watts=500.0,avg_eur_per_kwh=0.3,"
    "cost_electricity=0.15,cost_filament=0.2,cost_total=0.35"
)


async def test_a_print_job_is_written_as_one_line_with_escaped_tags() -> None:
    client, write_api = create_client()
    await client.write_print_job(**PRINT)
    assert len(write_api.writes) == 1
    write = write_api.writes[0]
    expected_tags = r"filename=my\ part\,v2\=final.gcode,spool_id=7,material=PLA,job_id=abc"
    assert write["record"] == f"print_job,{expected_tags} {FIELDS} {int(PRINT['timestamp'].timestamp())}"
    assert write["bucket"] == client._bucket
    assert write["org"] == client._org


async def test_an_electricity_price_is_written_as_one_line_with_its_time() -> None:
    client, write_api = create_client()
    moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    await client.write_electricity_price(moment, 0.27)
    assert [write["record"] for write in write_api.writes] == [
        f"electricity_price price=0.27 {int(moment.timestamp())}"
    ]


async def test_a_history_row_gets_an_iso_time_and_the_missing_tags_as_none() -> None:
    records = [FakeRecord({"filename": "a.gcode", "cost_total": 1.5})]
    client = InfluxClient(isolated_settings(), connection=FakeInfluxConnection(query_api=RecordingQueryApi(records)))
    rows = await client.query_history(limit=5)
    assert rows == [
        {"filename": "a.gcode", "cost_total": 1.5, "time": "2026-01-02T03:04:05Z", "spool_id": None, "material": None}
    ]


async def test_a_print_job_without_spool_material_or_job_id_has_only_the_filename_tag() -> None:
    client, write_api = create_client()
    await client.write_print_job(**(PRINT | {"spool_id": None, "material": None, "job_id": None}))
    assert write_api.writes[0]["record"].startswith("print_job,filename=my\\ part\\,v2\\=final.gcode ")


async def test_a_backslash_in_a_tag_is_escaped_before_the_other_characters() -> None:
    client, write_api = create_client()
    await client.write_print_job(**{**PRINT, "filename": "part\\", "job_id": None})
    assert write_api.writes[0]["record"].startswith("print_job,filename=part\\\\,spool_id=7,material=PLA ")


async def test_a_newline_in_a_tag_does_not_split_the_line() -> None:
    client, write_api = create_client()
    await client.write_print_job(**{**PRINT, "filename": "a\nb.gcode", "job_id": None})
    assert "\n" not in write_api.writes[0]["record"]
