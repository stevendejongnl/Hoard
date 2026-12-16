"""What the Control page may ask of the printer, as request models: each one checks its limits and becomes G-code."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.control.domain.commands import (
    BABYSTEP_LIMIT,
    EXTRUDE_DEFAULT_SPEED,
    EXTRUDE_LENGTH_LIMIT,
    EXTRUDE_SPEED_LIMIT,
    FLOW_PERCENT_MAXIMUM,
    FLOW_PERCENT_MINIMUM,
    MACRO_NAME_PATTERN,
    MOVE_DEFAULT_SPEED,
    MOVE_DISTANCE_LIMIT,
    MOVE_SPEED_LIMIT,
    PROBE_STEP_LIMIT,
    SPEED_PERCENT_MAXIMUM,
    SPEED_PERCENT_MINIMUM,
    babystep_script,
    extrude_script,
    fan_script,
    flow_script,
    heater_limit_text,
    home_script,
    move_script,
    probe_script,
    speed_script,
    temperature_script,
)

Axis = Literal["x", "y", "z"]


def refuse_zero(value: float) -> float:
    if value == 0:
        raise ValueError("must not be zero")
    return value


class MoveRequest(BaseModel):
    axis: Axis
    distance: float = Field(ge=-MOVE_DISTANCE_LIMIT, le=MOVE_DISTANCE_LIMIT)
    speed: int = Field(default=MOVE_DEFAULT_SPEED, ge=1, le=MOVE_SPEED_LIMIT)

    _distance_moves = field_validator("distance")(refuse_zero)

    def script(self) -> str:
        return move_script(self.axis, self.distance, self.speed)


class HomeRequest(BaseModel):
    axes: list[Axis] = []

    def script(self) -> str:
        return home_script(self.axes)


class ExtrudeRequest(BaseModel):
    length: float = Field(ge=-EXTRUDE_LENGTH_LIMIT, le=EXTRUDE_LENGTH_LIMIT)
    speed: int = Field(default=EXTRUDE_DEFAULT_SPEED, ge=1, le=EXTRUDE_SPEED_LIMIT)

    _length_moves = field_validator("length")(refuse_zero)

    def script(self) -> str:
        return extrude_script(self.length, self.speed)


class TemperatureRequest(BaseModel):
    heater: Literal["extruder", "heater_bed"]
    target: float = Field(ge=0)

    @model_validator(mode="after")
    def stay_within_the_heater_limit(self) -> "TemperatureRequest":
        text = heater_limit_text(self.heater, self.target)
        if text:
            raise ValueError(text)
        return self

    def script(self) -> str:
        return temperature_script(self.heater, self.target)


class SpeedRequest(BaseModel):
    percent: int = Field(ge=SPEED_PERCENT_MINIMUM, le=SPEED_PERCENT_MAXIMUM)

    def script(self) -> str:
        return speed_script(self.percent)


class FlowRequest(BaseModel):
    percent: int = Field(ge=FLOW_PERCENT_MINIMUM, le=FLOW_PERCENT_MAXIMUM)

    def script(self) -> str:
        return flow_script(self.percent)


class FanRequest(BaseModel):
    """The part fan when no name is given, otherwise the named fan."""

    percent: int = Field(ge=0, le=100)
    name: str | None = Field(default=None, pattern=MACRO_NAME_PATTERN)

    def script(self) -> str:
        return fan_script(self.percent, self.name)


class BabystepRequest(BaseModel):
    offset: float = Field(ge=-BABYSTEP_LIMIT, le=BABYSTEP_LIMIT)

    def script(self) -> str:
        return babystep_script(self.offset)


class ProbeRequest(BaseModel):
    """A step of the probe that is moved by hand, while the printer calibrates."""

    direction: Literal["up", "down"]
    step: float = Field(gt=0, le=PROBE_STEP_LIMIT)

    def script(self) -> str:
        return probe_script(self.direction, self.step)


class MacroRequest(BaseModel):
    name: str = Field(pattern=MACRO_NAME_PATTERN)

    def script(self) -> str:
        return self.name


class GcodeRequest(BaseModel):
    script: str

    @field_validator("script")
    @classmethod
    def have_a_line(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty")
        return value.strip()
