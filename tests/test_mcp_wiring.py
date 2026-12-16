import httpx

from app.bootstrap.app_factory import create_app
from app.main import app
from app.mcp.catalog import build_tool_definitions
from app.mcp.new_token import create_client_entry
from app.mcp.tokens import hash_token, parse_registered_clients
from tests.settings_fakes import isolated_settings


def test_the_clients_are_a_setting_that_is_empty_by_default_and_never_printed() -> None:
    assert isolated_settings().mcp_clients == ""
    assert "abc123" not in repr(isolated_settings(mcp_clients="claude:read:abc123"))


def test_every_tool_of_the_real_app_has_its_own_name() -> None:
    names = [tool.name for tool in build_tool_definitions(app.openapi())]
    assert len(names) == len(set(names))


def test_the_tools_of_the_real_app_cover_the_printer_the_spools_the_projects_and_the_power() -> None:
    names = {tool.name for tool in build_tool_definitions(app.openapi())}
    expected = {
        "pause_print",
        "cancel_print",
        "list_history",
        "create_spool",
        "list_projects",
        "power_off",
        "switch_on",
    }
    assert expected <= names


def test_a_new_client_entry_works_with_the_token_it_was_made_for() -> None:
    token, entry = create_client_entry("claude", "control")
    registered = parse_registered_clients(entry)
    assert list(registered) == [hash_token(token)]
    assert token not in entry


async def test_the_real_app_answers_mcp_only_to_a_client_that_is_registered(tmp_path) -> None:
    registered = isolated_settings(mcp_clients=f"claude:read:{hash_token('real-token')}", static_dir=str(tmp_path))
    real_app = create_app(registered)
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=real_app), base_url="http://hoard") as client:
        refused = await client.post("/mcp", json=message)
        accepted = await client.post("/mcp", json=message, headers={"Authorization": "Bearer real-token"})
    assert refused.status_code == 401
    names = {tool["name"] for tool in accepted.json()["result"]["tools"]}
    assert "list_history" in names
    assert "pause_print" not in names


TOOLS_THAT_CHANGE_THINGS_WITHOUT_APPROVAL = {
    "add_file", "add_link", "assign_spool", "cancel_auto_power_off", "cancel_print", "cancel_upload",
    "change_settings", "clear_project_cover", "clear_thumbnail_cache", "create_project", "create_spool",
    "delete_file", "delete_link", "delete_photo", "delete_project", "delete_spool", "emergency_stop",
    "firmware_restart", "import_printer_file", "link_print", "pause_print", "postpone_auto_power_off",
    "power_on", "recalculate_cost", "refresh_print_stats", "restart_klipper", "restore_costs", "resume_print",
    "set_hidden_rows", "set_project_cover", "set_verdicts", "start_printer_power", "stop_power_sequence",
    "subscribe", "switch_on", "unlink_print", "unsubscribe", "update_print", "update_project", "update_spool",
}  # fmt: skip


def test_every_tool_that_changes_something_without_approval_is_classified_on_purpose() -> None:
    unapproved = {
        tool.name for tool in build_tool_definitions(app.openapi()) if tool.method != "GET" and not tool.needs_approval
    }
    assert unapproved == TOOLS_THAT_CHANGE_THINGS_WITHOUT_APPROVAL
