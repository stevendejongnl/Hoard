"""What the MCP endpoint needs from the app: the server and the registered clients."""

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI

from app.mcp.api_request import InProcessApi
from app.mcp.catalog import build_tool_definitions
from app.mcp.server import McpServer
from app.mcp.tokens import McpClient, parse_registered_clients


def create_mcp_server_provider(app: FastAPI, app_version: str) -> Callable[[], McpServer]:
    """The MCP server of `app`, built on the first request, when every route of the app is in place."""
    servers: list[McpServer] = []

    def provide_mcp_server() -> McpServer:
        if not servers:
            servers.append(
                McpServer(
                    build_tool_definitions(app.openapi()),
                    InProcessApi(app),
                    version=app_version,
                    control_access=app.state.control_access,
                )
            )
        return servers[0]

    return provide_mcp_server


def create_client_reader(app_settings: Any) -> Callable[[], dict[str, McpClient]]:
    """Reads the registered MCP clients on every request, so a changed setting counts at once."""

    def read_registered_clients() -> dict[str, McpClient]:
        return parse_registered_clients(app_settings.mcp_clients)

    return read_registered_clients
