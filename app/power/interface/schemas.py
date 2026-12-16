"""The request bodies of the power routes."""

from pydantic import BaseModel, Field

from app.power.domain.auto_power_off import MAX_IDLE_MINUTES


class SettingsChange(BaseModel):
    # The published schema keeps its name from the module of the route that it came from.
    __module__ = "app.routes.auto_power_off"

    enabled: bool | None = None
    idle_minutes: int | None = Field(default=None, ge=1, le=MAX_IDLE_MINUTES)


class Postponement(BaseModel):
    minutes: int = Field(ge=1, le=MAX_IDLE_MINUTES)
