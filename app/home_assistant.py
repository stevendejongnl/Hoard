import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

import httpx
import websockets

from app.bootstrap.settings import Settings

log = logging.getLogger(__name__)

HistoryReader = Callable[[str, datetime, datetime], Awaitable[list[dict[str, Any]]]]


def _headers(app_settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {app_settings.ha_token}"}


async def get_printer_switch_state(
    app_settings: Settings, create_client: Callable[..., Any] = httpx.AsyncClient
) -> str:
    """The state of the printer's power switch: "on" or "off"."""
    async with create_client() as client:
        response = await client.get(
            f"{app_settings.ha_url}/api/states/{app_settings.ha_power_switch}",
            headers={"Authorization": f"Bearer {app_settings.ha_token}"},
            timeout=10,
        )
        response.raise_for_status()
        return response.json()["state"]


async def get_state(
    entity_id: str, app_settings: Settings, http_client_factory: Callable[[], Any] = httpx.AsyncClient
) -> dict[str, Any]:
    async with http_client_factory() as client:
        r = await client.get(
            f"{app_settings.ha_url}/api/states/{entity_id}",
            headers=_headers(app_settings),
            timeout=10,
        )
        r.raise_for_status()
        return r.json()


def energy_sensor_ids(app_settings: Settings) -> list[str]:
    """The configured energy sensors, oldest first."""
    return [name.strip() for name in app_settings.ha_energy_sensors.split(",") if name.strip()]


async def get_current_power(read_state: Callable[[str], Awaitable[dict[str, Any]]], app_settings: Settings) -> float:
    """The power now, in watts. Raises when the sensor cannot be read, so no reading is not a zero."""
    data = await read_state(app_settings.ha_power_sensor)
    return float(data["state"])


async def get_current_price(read_state: Callable[[str], Awaitable[dict[str, Any]]], app_settings: Settings) -> float:
    """The price now, per kWh. Raises when the sensor cannot be read, so no reading is not a zero."""
    data = await read_state(app_settings.ha_price_sensor)
    return float(data["state"])


async def get_history(
    entity_id: str,
    start: datetime,
    end: datetime,
    app_settings: Settings,
    http_client_factory: Callable[[], Any] = httpx.AsyncClient,
) -> list[dict[str, Any]]:
    params = {
        "filter_entity_id": entity_id,
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "minimal_response": "true",
        "no_attributes": "true",
    }
    async with http_client_factory() as client:
        r = await client.get(
            f"{app_settings.ha_url}/api/history/period/{start.isoformat()}",
            headers=_headers(app_settings),
            params=params,
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        return data[0] if data else []


def time_weighted_avg(states: list[dict[str, Any]], window_end: datetime | None = None) -> float:
    """Compute time-weighted average of numeric HA state history entries.

    window_end caps the last entry so it doesn't extend to datetime.now() for historical windows.
    """
    if not states:
        return 0.0
    cap = window_end if window_end is not None else datetime.now(UTC)
    total_weight = 0.0
    weighted_sum = 0.0
    for i, entry in enumerate(states):
        try:
            val = float(entry["state"])
        except (ValueError, KeyError):
            continue
        t_start = datetime.fromisoformat(entry["last_changed"].replace("Z", "+00:00"))
        if i + 1 < len(states):
            t_end = datetime.fromisoformat(states[i + 1]["last_changed"].replace("Z", "+00:00"))
        else:
            t_end = cap
        duration = (t_end - t_start).total_seconds()
        if duration > 0:
            weighted_sum += val * duration
            total_weight += duration
    return weighted_sum / total_weight if total_weight > 0 else 0.0


async def avg_power_over(
    start: datetime,
    end: datetime,
    app_settings: Settings,
    read_history: HistoryReader | None = None,
) -> float:
    read_history = read_history or partial(get_history, app_settings=app_settings)
    states = await read_history(app_settings.ha_power_sensor, start, end)
    return time_weighted_avg(states, window_end=end)


async def avg_price_over(
    start: datetime,
    end: datetime,
    influx_client: Any,
    app_settings: Settings,
    read_history: HistoryReader | None = None,
) -> float:
    """Return average electricity price for a window.

    Priority: InfluxDB (full history) → HA history (recent 10 days) → 0.
    """
    influx_price = await influx_client.query_avg_price_between(start, end)
    if influx_price is not None:
        return influx_price

    read_history = read_history or partial(get_history, app_settings=app_settings)
    states = await read_history(app_settings.ha_price_sensor, start, end)
    return time_weighted_avg(states, window_end=end)


async def avg_price_hours(
    influx_client: Any,
    app_settings: Settings,
    hours: int = 27,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> float:
    """Recent N-hour time-weighted average electricity price."""
    end = now()
    start = end - timedelta(hours=hours)
    return await avg_price_over(start, end, influx_client, app_settings)


def _websocket_url(base_url: str) -> str:
    return base_url.replace("http://", "ws://").replace("https://", "wss://") + "/api/websocket"


def _statistics_request(statistic_ids: list[str], start: datetime, end: datetime) -> dict[str, Any]:
    """The window is widened, so a statistic point just outside the print still brackets it."""
    return {
        "id": 1,
        "type": "recorder/statistics_during_period",
        "start_time": (start - timedelta(hours=1)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00"),
        "end_time": (end + timedelta(minutes=10)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00"),
        "statistic_ids": statistic_ids,
        "period": "5minute",
        "units": {"energy": "kWh"},
    }


async def _log_in(websocket: Any, access_token: str) -> bool:
    greeting = json.loads(await websocket.recv())
    if greeting.get("type") != "auth_required":
        return False
    await websocket.send(json.dumps({"type": "auth", "access_token": access_token}))
    answer = json.loads(await websocket.recv())
    return answer.get("type") == "auth_ok"


async def _ws_statistics_during_period(
    statistic_ids: list[str],
    start: datetime,
    end: datetime,
    app_settings: Any,
    connect: Callable[..., Any] = websockets.connect,
    timeout_seconds: float = 15,
) -> dict[str, list[dict[str, Any]]]:
    """Query HA long-term statistics via WebSocket.

    The REST endpoint (/api/statistics_during_period) was removed in HA 2026.
    The WebSocket message type recorder/statistics_during_period is the only way.
    Points use millisecond epoch timestamps in 'start'/'end' fields.
    """
    try:
        async with asyncio.timeout(timeout_seconds):
            return await _exchange_statistics(connect, app_settings, statistic_ids, start, end)
    except Exception as exc:
        log.warning("HA WebSocket statistics failed: %r", exc)
        return {}


async def _exchange_statistics(
    connect: Callable[..., Any], app_settings: Any, statistic_ids: list[str], start: datetime, end: datetime
) -> dict[str, list[dict[str, Any]]]:
    async with connect(_websocket_url(app_settings.ha_url), ping_interval=None, open_timeout=10) as websocket:
        if not await _log_in(websocket, app_settings.ha_token):
            return {}
        await websocket.send(json.dumps(_statistics_request(statistic_ids, start, end)))
        answer = json.loads(await websocket.recv())
        if not answer.get("success"):
            return {}
        result = answer.get("result", {})
        return result if isinstance(result, dict) else {}


STATISTICS_PERIOD_MS = 5 * 60 * 1000


def _summed_points(points: list[Any]) -> list[tuple[float, float]]:
    pairs = [(point.get("end", 0), point["sum"]) for point in points if point.get("sum") is not None]
    return sorted(pairs)


def _interpolate_sum(pairs: list[tuple[float, float]], moment_ms: float) -> float | None:
    """The counter at a moment, interpolated linearly between the points on both sides of it."""
    earlier = [pair for pair in pairs if pair[0] <= moment_ms]
    if not earlier:
        return None
    earlier_end, earlier_sum = earlier[-1]
    later = [pair for pair in pairs if pair[0] > moment_ms]
    if earlier_end == moment_ms or not later:
        return earlier_sum
    later_end, later_sum = later[0]
    share = (moment_ms - earlier_end) / (later_end - earlier_end)
    return earlier_sum + (later_sum - earlier_sum) * share


def _energy_delta(points: Any, start_ms: float, end_ms: float) -> float | None:
    """The energy between start and end, when the points bracket the window and it spans one period."""
    if not isinstance(points, list) or end_ms - start_ms < STATISTICS_PERIOD_MS:
        return None
    pairs = _summed_points(points)
    sum_before = _interpolate_sum(pairs, start_ms)
    sum_at_end = _interpolate_sum(pairs, end_ms)
    if sum_before is None or sum_at_end is None:
        return None
    return max(0.0, round(sum_at_end - sum_before, 4))


async def energy_used_kwh(
    start: datetime,
    end: datetime,
    app_settings: Settings,
    read_statistics: Callable[[list[str], datetime, datetime], Awaitable[dict[str, Any]]] | None = None,
) -> float | None:
    """Get exact kWh used between start and end using HA long-term statistics.

    Queries the configured energy entities (a plug that was renamed over the years keeps its old sensors in
    the list) via the WebSocket API.
    Returns None if no statistics cover the period.
    """
    sensor_ids = energy_sensor_ids(app_settings)
    if read_statistics is None:
        all_stats = await _ws_statistics_during_period(sensor_ids, start, end, app_settings=app_settings)
    else:
        all_stats = await read_statistics(sensor_ids, start, end)

    # Try each entity; use the first one that brackets the print window
    for entity_id in sensor_ids:
        delta = _energy_delta(all_stats.get(entity_id, []), start.timestamp() * 1000, end.timestamp() * 1000)
        if delta is not None:
            return delta
    return None


async def record_current_price(
    influx_client: Any,
    read_price: Callable[[], Awaitable[float]],
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> None:
    """Write the price that the price sensor shows now to InfluxDB, so a later cost can look it up."""
    price = await read_price()
    await influx_client.write_electricity_price(now(), price)


class HomeAssistantClient:
    """Home Assistant and the prices of InfluxDB, with the InfluxDB client and the settings it works with."""

    def __init__(
        self,
        influx_client: Any,
        app_settings: Settings,
        read_state: Callable[[str], Awaitable[dict[str, Any]]] | None = None,
    ) -> None:
        self._influx = influx_client
        self._read_state = read_state or partial(get_state, app_settings=app_settings)
        self._settings = app_settings

    async def get_state(self, entity_id: str) -> dict[str, Any]:
        return await self._read_state(entity_id)

    async def get_printer_switch_state(self, create_client: Callable[..., Any] = httpx.AsyncClient) -> str:
        return await get_printer_switch_state(self._settings, create_client)

    async def get_current_power(self) -> float:
        return await get_current_power(self._read_state, self._settings)

    async def get_current_price(self) -> float:
        return await get_current_price(self._read_state, self._settings)

    async def avg_power_over(self, start: datetime, end: datetime) -> float:
        return await avg_power_over(start, end, app_settings=self._settings)

    async def avg_price_over(self, start: datetime, end: datetime) -> float:
        return await avg_price_over(start, end, self._influx, self._settings)

    async def avg_price_hours(self, hours: int = 27, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> float:
        return await avg_price_hours(self._influx, self._settings, hours, now)

    async def energy_used_kwh(self, start: datetime, end: datetime) -> float | None:
        return await energy_used_kwh(start, end, app_settings=self._settings)

    async def record_current_price(self, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        await record_current_price(self._influx, self.get_current_price, now=now)
