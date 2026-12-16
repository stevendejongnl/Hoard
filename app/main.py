"""The entry point of the server: `uvicorn app.main:app`."""

import logging

from app.bootstrap.app_factory import create_app

logging.basicConfig(level=logging.INFO)

app = create_app()
