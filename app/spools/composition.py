"""The one file of the spools context that the rest of the app imports besides its contracts."""

from app.spools.interface.routes import router

__all__ = ["router"]
