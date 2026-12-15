from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    moonraker_url: str = "http://localhost:7125"
    moonraker_ws: str = "ws://localhost:7125/websocket"
    ha_url: str = "http://localhost:8123"
    ha_token: str = Field(default="", repr=False)
    # The Home Assistant entities that Hoard reads and switches. Map them to the names of your own setup.
    ha_power_sensor: str = "sensor.3d_printer_power"
    ha_price_sensor: str = "sensor.electricity_price_all_in"
    ha_power_switch: str = "switch.3d_printer"
    # More switches to control from the dashboard, as a JSON list in display order, for example
    # '[{"label": "Pi", "entity": "switch.pi_outlet"}, {"label": "Printer power", "printer": true, "requires": "Pi"}]',
    # or as comma separated Label=entity pairs. Any switch, light or input_boolean works.
    ha_switches: str = ""
    # Energy sensors (kWh, total increasing), oldest first, separated by commas: a plug that was replaced or
    # renamed keeps its old sensor here, so older prints can still be worked out.
    ha_energy_sensors: str = "sensor.3d_printer_energy"
    influxdb_url: str = "http://localhost:8086"
    influxdb_token: str = Field(default="", repr=False)
    influxdb_org: str = "my-org"
    influxdb_bucket: str = "home"
    database_path: str = "/data/hoard.db"
    static_dir: str = "static"
    # Empty means a folder next to the database: that folder is on the persistent volume of a deployment.
    uploads_dir: str = ""
    # The most that one upload may be, in megabytes; 0 is no limit. The cluster needs none: the only limit on the way
    # in is the 100 MB of a single request on the Cloudflare free plan, which is why a big file is sent in parts.
    max_upload_megabytes: int = Field(default=0, ge=0)
    # The size of one part of a big upload, from 1 to 90 megabytes. Keep it under the request limit of the proxy in front.
    upload_chunk_megabytes: int = Field(default=50, ge=1, le=90)
    redis_url: str = "redis://localhost:6379"
    vapid_public_key: str = ""
    vapid_private_key: str = Field(default="", repr=False)
    vapid_subject: str = "mailto:admin@example.com"

    # Print failure detection stays off while detector_url is empty. The detector is a separate container, for
    # example Obico's ml_api. It fetches the camera image itself, so detector_snapshot_url is an address that the
    # detector can open without a login: the in-cluster address of Hoard, not the public one.
    detector_url: str = ""
    detector_token: str = Field(default="", repr=False)
    detector_snapshot_url: str = "http://hoard/api/webcams/0/snapshot"
    # Which detector judges the camera image: obico (the container behind detector_url), vision (a vision model,
    # which needs vision_api_key and sends the camera image out of the network), or chained (obico first, and the
    # vision model only for a score between chained_low and chained_high).
    detector_backend: Literal["obico", "vision", "chained"] = "obico"
    vision_api_key: str = Field(default="", repr=False)
    vision_model: str = "claude-haiku-5-5"
    vision_base_url: str = "https://api.anthropic.com"
    chained_low: float = 0.3
    chained_high: float = 0.7

    # The clients of the MCP endpoint (/mcp), as comma separated name:scope:hash entries. The scope is read, control
    # or admin; the hash is the SHA-256 of the client's token. Make an entry with `python -m app.mcp.new_token`.
    mcp_clients: str = Field(default="", repr=False)

    model_config = {"env_file": ".env", "extra": "ignore"}

    @model_validator(mode="after")
    def keep_the_chained_band_open(self) -> "Settings":
        if self.chained_low >= self.chained_high:
            raise ValueError("chained_low must be lower than chained_high")
        return self

    @model_validator(mode="after")
    def place_uploads_next_to_the_database(self) -> "Settings":
        if not self.uploads_dir:
            self.uploads_dir = str(Path(self.database_path).parent / "uploads")
        return self


settings = Settings()
