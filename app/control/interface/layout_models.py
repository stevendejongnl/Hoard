"""The request model of the layout of the Control page."""

from pydantic import BaseModel, model_validator

from app.control.domain.layout import find_layout_problem


class ControlLayout(BaseModel):
    """Cards missing from `order` are put after the others by the page, so a new card is never lost."""

    order: list[str] = []
    spans: dict[str, int] = {}
    hidden: list[str] = []

    @model_validator(mode="after")
    def make_sense(self) -> "ControlLayout":
        problem = find_layout_problem(self.order, self.spans, self.hidden)
        if problem:
            raise ValueError(problem)
        return self
