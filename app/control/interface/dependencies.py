"""The providers of the control routes. A test replaces one in `app.dependency_overrides` with a fake."""

from typing import Annotated

from fastapi import Depends, Request

from app.control.application.ports import ControlLayoutRepository


def provide_control_layouts(request: Request) -> ControlLayoutRepository:
    return request.app.state.control_layouts


ControlLayouts = Annotated[ControlLayoutRepository, Depends(provide_control_layouts)]
