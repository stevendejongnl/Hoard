"""The samples of the temperature chart, from the series that Moonraker stores: one value a second, the newest last."""


def read_series(store: dict, heater: str, key: str) -> list[float]:
    return store.get(heater, {}).get(key, [])


def pick_value(series: list[float], age_seconds: int, fallback: float = 0.0) -> float:
    return series[len(series) - 1 - age_seconds] if age_seconds < len(series) else fallback


def list_ages(store: dict, window_seconds: int, interval_seconds: int) -> list[int]:
    sample_count = len(read_series(store, "extruder", "temperatures"))
    ages = [age for age in range(0, window_seconds + 1, interval_seconds) if age < sample_count]
    return ages[::-1]


def create_sample(store: dict, age_seconds: int) -> dict:
    return {
        "age_seconds": age_seconds,
        "hotend_actual": pick_value(read_series(store, "extruder", "temperatures"), age_seconds),
        "hotend_target": pick_value(read_series(store, "extruder", "targets"), age_seconds),
        "bed_actual": pick_value(read_series(store, "heater_bed", "temperatures"), age_seconds),
        "bed_target": pick_value(read_series(store, "heater_bed", "targets"), age_seconds),
    }


def describe_temperature_history(store: dict, window_seconds: int, interval_seconds: int) -> dict:
    ages = list_ages(store, window_seconds, interval_seconds)
    return {"samples": [create_sample(store, age) for age in ages]}
