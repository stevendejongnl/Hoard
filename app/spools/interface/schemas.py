from pydantic import BaseModel


class SpoolCreate(BaseModel):
    brand: str
    material: str
    color: str
    color_hex: str | None = None
    cost_per_gram: float
    initial_weight_g: float
    current_weight_g: float
    notes: str | None = None
    active: bool = False
    tag_id: str | None = None


class SpoolUpdate(BaseModel):
    brand: str | None = None
    material: str | None = None
    color: str | None = None
    color_hex: str | None = None
    cost_per_gram: float | None = None
    initial_weight_g: float | None = None
    current_weight_g: float | None = None
    notes: str | None = None
    active: bool | None = None
    tag_id: str | None = None
