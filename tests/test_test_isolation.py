"""The tests never read the env file of the developer, so they never reach a real Home Assistant or InfluxDB."""

import ast
from pathlib import Path

from app.main import app
from tests.settings_fakes import IsolatedSettings

TESTS_DIRECTORY = Path(__file__).resolve().parent


def calls_settings_without_an_env_file(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    if not isinstance(node.func, ast.Name) or node.func.id != "Settings":
        return False
    return "_env_file" not in {keyword.arg for keyword in node.keywords}


def offending_lines(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    return [f"{path.name}:{node.lineno}" for node in ast.walk(tree) if calls_settings_without_an_env_file(node)]


def test_no_test_builds_settings_that_read_the_env_file() -> None:
    offenders = [line for path in sorted(TESTS_DIRECTORY.glob("*.py")) for line in offending_lines(path)]
    assert offenders == []


def test_the_app_that_the_tests_share_starts_with_isolated_settings() -> None:
    assert isinstance(app.state.settings, IsolatedSettings)
