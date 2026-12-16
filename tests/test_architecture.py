"""The import rules of the layers, checked on the syntax tree of every module under app/.

A rule lists the violations that exist today as an allowlist. The allowlist can only shrink: a module that no
longer breaks a rule must leave the list, and a new violation fails the test.
"""

import ast
from pathlib import Path

from app.health import contracts as health_contracts
from app.printing import contracts as printing_contracts

APP_DIRECTORY = Path(__file__).resolve().parent.parent / "app"

# Modules with the rules of the domain only: no web framework, no HTTP client, no database driver, no routes.
PURE_MODULES = (
    "file_names",
    "frame_rate",
    "threshold_tuning",
)
FORBIDDEN_FOR_PURE_MODULES = ("fastapi", "httpx", "aiosqlite", "app.routes")
SQL_DRIVERS = ("aiosqlite", "sqlite3")

# The route modules that still import the database module (for a type), or a SQL driver, or open a connection.
ROUTES_THAT_IMPORT_THE_DATABASE_MODULE: set[str] = set()
ROUTES_THAT_IMPORT_A_SQL_DRIVER: set[str] = set()
ROUTES_THAT_OPEN_A_CONNECTION: set[str] = set()


def parse_module(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), filename=str(path))


def imported_names(tree: ast.AST) -> set[str]:
    """Every module a file imports, as dotted names. `from app import db` counts as `app` and `app.db`."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def is_inside(name: str, package: str) -> bool:
    return name == package or name.startswith(f"{package}.")


def imports_any(tree: ast.AST, packages: tuple[str, ...]) -> bool:
    return any(is_inside(name, package) for name in imported_names(tree) for package in packages)


def opens_a_connection(tree: ast.AST) -> bool:
    return any(isinstance(node, ast.Attribute) and node.attr == "open_connection" for node in ast.walk(tree))


def route_files() -> list[Path]:
    return sorted((APP_DIRECTORY / "routes").glob("*.py"))


def route_names_that(rule) -> set[str]:
    return {path.name for path in route_files() if rule(parse_module(path))}


def pure_module_violations() -> dict[str, bool]:
    return {
        name: imports_any(parse_module(APP_DIRECTORY / f"{name}.py"), FORBIDDEN_FOR_PURE_MODULES)
        for name in PURE_MODULES
    }


def test_the_rules_see_an_import_in_source_text():
    tree = ast.parse("import httpx\nfrom app import db\nfrom app.routes.history import router\n")
    assert imports_any(tree, ("httpx",))
    assert imports_any(tree, ("app.db",))
    assert imports_any(tree, ("app.routes",))
    assert not imports_any(tree, ("fastapi",))


def test_the_rules_see_an_open_connection_in_source_text():
    assert opens_a_connection(ast.parse("async with database.open_connection() as connection: ..."))
    assert not opens_a_connection(ast.parse("await database.list_spools()"))


def test_the_pure_modules_exist():
    assert [name for name in PURE_MODULES if not (APP_DIRECTORY / f"{name}.py").exists()] == []


def test_a_pure_module_imports_no_framework_client_driver_or_route():
    assert [name for name, violates in pure_module_violations().items() if violates] == []


def test_a_route_imports_the_database_module_only_where_it_is_allowed():
    found = route_names_that(lambda tree: imports_any(tree, ("app.db",)))
    assert found == ROUTES_THAT_IMPORT_THE_DATABASE_MODULE


def test_a_route_imports_a_sql_driver_only_where_it_is_allowed():
    found = route_names_that(lambda tree: imports_any(tree, SQL_DRIVERS))
    assert found == ROUTES_THAT_IMPORT_A_SQL_DRIVER


def test_a_route_opens_a_database_connection_only_where_it_is_allowed():
    found = route_names_that(opens_a_connection)
    assert found == ROUTES_THAT_OPEN_A_CONNECTION


# The composition root builds the cache, the recorder, the state tracker and the push notifier, once per app.
BOOTSTRAP_DIRECTORY = APP_DIRECTORY / "bootstrap"
COMPOSITION_ROOT = {BOOTSTRAP_DIRECTORY / "services.py"}
SINGLETON_CLASSES = (
    "RedisCache",
    "PrintRecorder",
    "PrinterStateTracker",
    "PushNotifier",
    "ThumbnailCache",
    "FrameRates",
    "SSEHub",
    "ControlAccess",
)


def app_module_paths() -> list[Path]:
    return sorted(path for path in APP_DIRECTORY.rglob("*.py") if path.name != "__init__.py")


def module_level_instances(tree: ast.Module, class_names: tuple[str, ...]) -> list[str]:
    """The names bound at module level to a call of one of the classes."""
    found: list[str] = []
    for node in tree.body:
        if not isinstance(node, ast.Assign | ast.AnnAssign) or not isinstance(node.value, ast.Call):
            continue
        function = node.value.func
        called = function.id if isinstance(function, ast.Name) else getattr(function, "attr", "")
        if called in class_names:
            found.append(called)
    return found


def modules_outside_the_root_that(rule) -> set[str]:
    return {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if path not in COMPOSITION_ROOT and rule(parse_module(path))
    }


def test_the_rules_of_the_root_exempt_only_the_module_that_builds_the_services():
    checked = modules_outside_the_root_that(lambda tree: True)
    assert "bootstrap/services.py" not in checked
    assert checked >= {f"bootstrap/{name}.py" for name in ("app_factory", "background", "event_stream", "lifespan")}
    assert checked >= {f"bootstrap/{name}.py" for name in ("mcp_wiring", "settings", "static_site")}


def test_the_rules_see_a_module_level_instance_in_source_text():
    tree = ast.parse("store = RedisCache()\nnotifier: PushNotifier = PushNotifier(db)\nother = Thing()\n")
    assert module_level_instances(tree, SINGLETON_CLASSES) == ["RedisCache", "PushNotifier"]
    assert module_level_instances(ast.parse("def build():\n    return RedisCache()\n"), SINGLETON_CLASSES) == []


def test_no_module_outside_the_root_defines_an_instance_of_a_singleton_class():
    found = modules_outside_the_root_that(lambda tree: module_level_instances(tree, SINGLETON_CLASSES))
    assert found == set()


def test_only_the_composition_root_imports_the_cache_module():
    found = modules_outside_the_root_that(lambda tree: imports_any(tree, ("app.cache",)))
    assert found == set()


def test_the_cache_module_has_no_module_level_state_or_global_statement():
    tree = parse_module(APP_DIRECTORY / "cache.py")
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.Global)]
    assert module_level_instances(tree, ("RedisCache",)) == []


def imports_a_name(tree: ast.AST, dotted_names: tuple[str, ...]) -> bool:
    return bool(imported_names(tree) & set(dotted_names))


def test_the_rules_see_an_imported_instance_in_source_text():
    tree = ast.parse(
        "from app.platform.moonraker.client import moonraker as default_moonraker\nfrom app.platform.moonraker.client import MoonrakerClient\n"
    )
    assert imports_a_name(tree, ("app.platform.moonraker.client.moonraker",))
    assert not imports_a_name(
        ast.parse("from app.platform.moonraker.client import MoonrakerClient\n"),
        ("app.platform.moonraker.client.moonraker",),
    )


def test_no_module_outside_the_root_creates_or_imports_a_moonraker_instance():
    created = modules_outside_the_root_that(lambda tree: module_level_instances(tree, ("MoonrakerClient",)))
    imported = modules_outside_the_root_that(
        lambda tree: imports_a_name(tree, ("app.platform.moonraker.client.moonraker",))
    )
    assert created == set()
    assert imported == set()


def test_no_module_outside_the_root_creates_or_imports_a_printer_power_or_power_sequence_instance():
    created = modules_outside_the_root_that(
        lambda tree: module_level_instances(tree, ("PrinterPower", "PowerSequence"))
    )
    imported = modules_outside_the_root_that(
        lambda tree: imports_a_name(
            tree,
            (
                "app.power.application.printer_power.printer_power",
                "app.power.composition_power_sequence.power_sequence",
            ),
        )
    )
    assert created == set()
    assert imported == set()


def imports_a_module_from_the_app_package(tree: ast.AST, module_name: str) -> bool:
    """True for `from app import <module_name>`, which hands the module around as if it were an instance."""
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "app"
        and module_name in [alias.name for alias in node.names]
        for node in ast.walk(tree)
    )


def test_the_rules_see_a_module_imported_as_an_instance_in_source_text():
    assert imports_a_module_from_the_app_package(ast.parse("from app import home_assistant, cache\n"), "home_assistant")
    assert not imports_a_module_from_the_app_package(
        ast.parse("from app.home_assistant import HomeAssistantClient\n"), "home_assistant"
    )


def test_no_module_outside_the_root_creates_or_imports_a_home_assistant_instance():
    created = modules_outside_the_root_that(lambda tree: module_level_instances(tree, ("HomeAssistantClient",)))
    imported = modules_outside_the_root_that(lambda tree: imports_a_module_from_the_app_package(tree, "home_assistant"))
    assert created == set()
    assert imported == set()


def test_no_module_outside_the_root_creates_or_imports_an_influx_instance():
    created = modules_outside_the_root_that(lambda tree: module_level_instances(tree, ("InfluxClient",)))
    imported = modules_outside_the_root_that(lambda tree: imports_a_name(tree, ("app.influx.influx",)))
    assert created == set()
    assert imported == set()


def test_no_module_outside_the_root_imports_the_event_hub_or_control_access_instance():
    imported = modules_outside_the_root_that(
        lambda tree: imports_a_name(
            tree, ("app.server_sent_events.hub", "app.control.application.control_access.control_access")
        )
    )
    assert imported == set()


def test_no_module_imports_a_settings_instance_of_the_settings_module():
    imported = modules_outside_the_root_that(lambda tree: imports_a_name(tree, ("app.bootstrap.settings.settings",)))
    assert imported == set()


def test_the_settings_module_has_no_module_level_settings_instance():
    tree = parse_module(BOOTSTRAP_DIRECTORY / "settings.py")
    assert module_level_instances(tree, ("Settings",)) == []


# The platform code talks to the outside world for any context: it knows no context and nothing of the app above it.
PLATFORM_DIRECTORY = APP_DIRECTORY / "platform"
ALLOWED_APP_IMPORTS_OF_THE_PLATFORM = ("app.platform", "app.file_names")


def test_the_moonraker_client_and_its_circuit_breaker_live_in_the_platform():
    assert {path.name for path in modules_in(PLATFORM_DIRECTORY / "moonraker")} >= {"circuit_breaker.py", "client.py"}
    old = ("moonraker.py", "moonraker_connection.py")
    assert [name for name in old if (APP_DIRECTORY / name).exists()] == []


def test_the_platform_imports_no_context_and_nothing_else_of_the_app():
    found = {
        name
        for path in modules_in(PLATFORM_DIRECTORY)
        for name in imported_names(parse_module(path))
        if is_inside(name, "app") and not any(is_inside(name, ok) for ok in ALLOWED_APP_IMPORTS_OF_THE_PLATFORM)
    }
    assert found == set()


# The spools context: its domain is pure, and the rest of the app reaches it only through its contracts.
SPOOLS_DIRECTORY = APP_DIRECTORY / "spools"
FORBIDDEN_FOR_A_DOMAIN = (
    "fastapi",
    "starlette",
    "pydantic",
    "httpx",
    "aiosqlite",
    "sqlite3",
    "app.routes",
    "app.platform",
)


def modules_in(directory: Path) -> list[Path]:
    return sorted(path for path in directory.rglob("*.py") if path.name != "__init__.py")


def test_the_rules_see_a_module_of_another_context_in_source_text():
    assert imports_any(ast.parse("from app.spools.domain.filament import MM_TO_GRAMS\n"), ("app.spools",))
    assert not imports_any(ast.parse("from app.spools_other import x\n"), ("app.spools",))


def test_the_spools_domain_has_modules():
    assert modules_in(SPOOLS_DIRECTORY / "domain")


def test_the_spools_domain_imports_no_framework_client_driver_or_route():
    found = [
        path.name
        for path in modules_in(SPOOLS_DIRECTORY / "domain")
        if imports_any(parse_module(path), FORBIDDEN_FOR_A_DOMAIN)
    ]
    assert found == []


def test_the_spools_application_imports_no_framework_client_driver_or_infrastructure():
    forbidden = (*FORBIDDEN_FOR_A_DOMAIN, "app.spools.infrastructure", "app.spools.interface")
    found = [
        path.name for path in modules_in(SPOOLS_DIRECTORY / "application") if imports_any(parse_module(path), forbidden)
    ]
    assert found == []


def test_only_the_contracts_and_the_composition_of_spools_are_imported_from_outside_the_context():
    allowed = ("app.spools.contracts", "app.spools.composition")
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if SPOOLS_DIRECTORY not in path.parents
        and any(
            is_inside(name, "app.spools") and not any(is_inside(name, ok) for ok in allowed)
            for name in imported_names(parse_module(path))
        )
    }
    assert found == set()


def test_the_spools_interface_and_infrastructure_do_not_import_each_other():
    interface = [
        path.name
        for path in modules_in(SPOOLS_DIRECTORY / "interface")
        if imports_any(parse_module(path), ("app.spools.infrastructure", "aiosqlite", "sqlite3"))
    ]
    infrastructure = [
        path.name
        for path in modules_in(SPOOLS_DIRECTORY / "infrastructure")
        if imports_any(parse_module(path), ("app.spools.interface", "fastapi"))
    ]
    assert (interface, infrastructure) == ([], [])


# The power context: its domain is pure and its application knows no framework, client, driver or adapter.
POWER_DIRECTORY = APP_DIRECTORY / "power"


def test_the_power_domain_has_modules():
    assert modules_in(POWER_DIRECTORY / "domain")


def test_the_power_domain_imports_no_framework_client_driver_or_route():
    found = [
        path.name
        for path in modules_in(POWER_DIRECTORY / "domain")
        if imports_any(parse_module(path), FORBIDDEN_FOR_A_DOMAIN)
    ]
    assert found == []


def test_the_power_application_imports_no_framework_client_driver_or_adapter():
    forbidden = (*FORBIDDEN_FOR_A_DOMAIN, "app.power.infrastructure", "app.power.interface")
    found = [
        path.name for path in modules_in(POWER_DIRECTORY / "application") if imports_any(parse_module(path), forbidden)
    ]
    assert found == []


def test_only_the_contracts_and_the_composition_of_power_are_imported_from_outside_the_context():
    allowed = ("app.power.contracts", "app.power.composition")
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if POWER_DIRECTORY not in path.parents
        and any(
            is_inside(name, "app.power") and not any(is_inside(name, ok) for ok in allowed)
            for name in imported_names(parse_module(path))
        )
    }
    assert found == set()


def test_the_power_interface_and_infrastructure_do_not_import_each_other():
    interface = [
        path.name
        for path in modules_in(POWER_DIRECTORY / "interface")
        if imports_any(parse_module(path), ("app.power.infrastructure", "aiosqlite", "sqlite3"))
    ]
    infrastructure = [
        path.name
        for path in modules_in(POWER_DIRECTORY / "infrastructure")
        if imports_any(parse_module(path), ("app.power.interface", "fastapi"))
    ]
    assert (interface, infrastructure) == ([], [])


def test_the_power_routes_live_in_the_interface_of_the_context():
    names = {path.name for path in route_files()}
    assert names & {"auto_power_off.py", "power_sequence.py"} == set()
    assert {path.name for path in modules_in(POWER_DIRECTORY / "interface")} >= {
        "auto_power_off_routes.py",
        "power_sequence_routes.py",
        "switch_routes.py",
    }


PROJECTS_DIRECTORY = APP_DIRECTORY / "projects"


def test_the_projects_domain_has_modules():
    assert modules_in(PROJECTS_DIRECTORY / "domain")


def test_the_projects_domain_imports_no_framework_client_driver_or_route():
    found = [
        path.name
        for path in modules_in(PROJECTS_DIRECTORY / "domain")
        if imports_any(parse_module(path), FORBIDDEN_FOR_A_DOMAIN)
    ]
    assert found == []


def test_the_projects_application_imports_no_framework_client_driver_or_infrastructure():
    forbidden = (*FORBIDDEN_FOR_A_DOMAIN, "app.projects.infrastructure", "app.projects.interface")
    found = [
        path.name
        for path in modules_in(PROJECTS_DIRECTORY / "application")
        if imports_any(parse_module(path), forbidden)
    ]
    assert found == []


def test_only_the_contracts_and_the_composition_of_projects_are_imported_from_outside_the_context():
    allowed = ("app.projects.contracts", "app.projects.composition")
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if PROJECTS_DIRECTORY not in path.parents
        and any(
            is_inside(name, "app.projects") and not any(is_inside(name, ok) for ok in allowed)
            for name in imported_names(parse_module(path))
        )
    }
    assert found == set()


def test_the_projects_interface_and_infrastructure_do_not_import_each_other():
    interface = [
        path.name
        for path in modules_in(PROJECTS_DIRECTORY / "interface")
        if imports_any(parse_module(path), ("app.projects.infrastructure", "aiosqlite", "sqlite3"))
    ]
    infrastructure = [
        path.name
        for path in modules_in(PROJECTS_DIRECTORY / "infrastructure")
        if imports_any(parse_module(path), ("app.projects.interface", "fastapi"))
    ]
    assert (interface, infrastructure) == ([], [])


def test_the_project_routes_live_in_the_interface_of_the_context():
    assert "projects.py" not in {path.name for path in route_files()}
    assert {path.name for path in modules_in(PROJECTS_DIRECTORY / "interface")} >= {"routes.py", "schemas.py"}


CONTROL_DIRECTORY = APP_DIRECTORY / "control"


def test_the_control_domain_has_modules():
    assert modules_in(CONTROL_DIRECTORY / "domain")


def test_the_control_domain_imports_no_framework_client_driver_or_route():
    found = [
        path.name
        for path in modules_in(CONTROL_DIRECTORY / "domain")
        if imports_any(parse_module(path), FORBIDDEN_FOR_A_DOMAIN)
    ]
    assert found == []


def test_the_control_application_imports_no_framework_client_driver_or_adapter():
    forbidden = (*FORBIDDEN_FOR_A_DOMAIN, "app.control.infrastructure", "app.control.interface")
    found = [
        path.name
        for path in modules_in(CONTROL_DIRECTORY / "application")
        if imports_any(parse_module(path), forbidden)
    ]
    assert found == []


def test_only_the_contracts_and_the_composition_of_control_are_imported_from_outside_the_context():
    allowed = ("app.control.contracts", "app.control.composition")
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if CONTROL_DIRECTORY not in path.parents
        and any(
            is_inside(name, "app.control") and not any(is_inside(name, ok) for ok in allowed)
            for name in imported_names(parse_module(path))
        )
    }
    assert found == set()


def test_the_control_interface_and_infrastructure_do_not_import_each_other():
    interface = [
        path.name
        for path in modules_in(CONTROL_DIRECTORY / "interface")
        if imports_any(parse_module(path), ("app.control.infrastructure", "aiosqlite", "sqlite3"))
    ]
    infrastructure = [
        path.name
        for path in modules_in(CONTROL_DIRECTORY / "infrastructure")
        if imports_any(parse_module(path), ("app.control.interface", "fastapi"))
    ]
    assert (interface, infrastructure) == ([], [])


def test_the_control_routes_live_in_the_interface_of_the_context():
    names = {path.name for path in route_files()}
    old = {"control.py", "control_access.py", "control_layout.py", "printer_commands.py", "temperatures.py"}
    assert names & old == set()
    assert not (APP_DIRECTORY / "control_layout.py").exists()
    assert {path.name for path in modules_in(CONTROL_DIRECTORY / "interface")} >= {
        "access_routes.py",
        "klipper_routes.py",
        "layout_routes.py",
        "printer_routes.py",
        "request_models.py",
        "temperature_routes.py",
    }


def test_the_temperature_routes_reach_the_printer_only_through_the_readings():
    imported = imported_names(parse_module(CONTROL_DIRECTORY / "interface" / "temperature_routes.py"))
    forbidden = ("app.routes", "app.platform.moonraker")
    assert sorted(name for name in imported if any(is_inside(name, package) for package in forbidden)) == []


def used_names(tree: ast.AST) -> set[str]:
    """The names a module reads, and the names it takes from another module."""
    read = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
    return read | {name.rsplit(".", 1)[-1] for name in imported_names(tree)}


def defined_names(tree: ast.Module) -> set[str]:
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    targets = [target for node in tree.body if isinstance(node, ast.Assign) for target in node.targets]
    return functions | {target.id for target in targets if isinstance(target, ast.Name)}


def test_the_rules_see_a_defined_and_a_used_name_in_source_text():
    tree = ast.parse("from app.x import taken\nAlias = make(provide)\ndef provide(): ...\n")
    assert defined_names(tree) == {"Alias", "provide"}
    assert used_names(tree) >= {"taken", "make", "provide"}
    assert "Alias" not in used_names(tree)


def test_every_provider_and_alias_of_the_route_dependencies_is_used():
    dependencies = APP_DIRECTORY / "routes" / "dependencies.py"
    used = set().union(*(used_names(parse_module(path)) for path in app_module_paths()))
    assert sorted(defined_names(parse_module(dependencies)) - used) == []


def test_the_klipper_routes_reach_the_printer_and_its_power_only_through_the_console():
    imported = imported_names(parse_module(CONTROL_DIRECTORY / "interface" / "klipper_routes.py"))
    forbidden = ("app.routes", "app.power", "app.platform.moonraker")
    assert sorted(name for name in imported if any(is_inside(name, package) for package in forbidden)) == []


# The health context: its domain is pure, and the rest of the app reaches it only through its contracts.
HEALTH_DIRECTORY = APP_DIRECTORY / "health"


def imports_of_the_app_outside(tree: ast.AST, package: str) -> set[str]:
    return {name for name in imported_names(tree) if is_inside(name, "app") and not is_inside(name, package)}


def test_the_rules_see_an_import_of_the_app_outside_a_package_in_source_text():
    tree = ast.parse("from app.power.contracts import x\nfrom app.health.domain.host_objects import y\nimport math\n")
    assert imports_of_the_app_outside(tree, "app.health.domain") == {"app.power.contracts", "app.power.contracts.x"}


def test_the_health_domain_has_modules():
    assert modules_in(HEALTH_DIRECTORY / "domain")


def test_the_health_domain_imports_no_framework_client_driver_or_route():
    found = [
        path.name
        for path in modules_in(HEALTH_DIRECTORY / "domain")
        if imports_any(parse_module(path), FORBIDDEN_FOR_A_DOMAIN)
    ]
    assert found == []


def test_the_health_domain_imports_nothing_else_of_the_app():
    found = [
        path.name
        for path in modules_in(HEALTH_DIRECTORY / "domain")
        if imports_of_the_app_outside(parse_module(path), "app.health.domain")
    ]
    assert found == []


def test_only_the_contracts_and_the_composition_of_health_are_imported_from_outside_the_context():
    allowed = ("app.health.contracts", "app.health.composition")
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if HEALTH_DIRECTORY not in path.parents
        and any(
            is_inside(name, "app.health") and not any(is_inside(name, ok) for ok in allowed)
            for name in imported_names(parse_module(path))
        )
    }
    assert found == set()


def test_the_health_application_has_modules():
    assert modules_in(HEALTH_DIRECTORY / "application")


def test_the_health_application_imports_no_framework_client_driver_or_adapter():
    forbidden = (*FORBIDDEN_FOR_A_DOMAIN, "app.health.infrastructure", "app.health.interface")
    found = [
        path.name for path in modules_in(HEALTH_DIRECTORY / "application") if imports_any(parse_module(path), forbidden)
    ]
    assert found == []


def test_the_health_application_imports_only_its_context_and_the_contracts_of_other_contexts():
    allowed = ("app.health.domain", "app.health.application", "app.power.contracts", "app.shared")
    found = {
        name
        for path in modules_in(HEALTH_DIRECTORY / "application")
        for name in imported_names(parse_module(path))
        if is_inside(name, "app") and not any(is_inside(name, ok) for ok in allowed)
    }
    assert found == set()


def test_the_health_interface_and_infrastructure_do_not_import_each_other():
    interface = [
        path.name
        for path in modules_in(HEALTH_DIRECTORY / "interface")
        if imports_any(parse_module(path), ("app.health.infrastructure", "aiosqlite", "sqlite3"))
    ]
    infrastructure = [
        path.name
        for path in modules_in(HEALTH_DIRECTORY / "infrastructure")
        if imports_any(parse_module(path), ("app.health.interface", "fastapi"))
    ]
    assert (interface, infrastructure) == ([], [])


def test_the_health_use_cases_no_longer_live_at_the_top_of_the_app():
    old = ("system_readings.py", "system_faults.py", "system_snapshot.py")
    assert [name for name in old if (APP_DIRECTORY / name).exists()] == []


def test_the_health_routes_live_in_the_interface_of_the_context():
    assert "system.py" not in {path.name for path in route_files()}
    assert {path.name for path in modules_in(HEALTH_DIRECTORY / "interface")} >= {
        "dependencies.py",
        "system_routes.py",
    }


# The printing context: its domain is pure, and the rest of the app reaches it only through its contracts.
PRINTING_DIRECTORY = APP_DIRECTORY / "printing"


def test_the_printing_domain_has_modules():
    assert modules_in(PRINTING_DIRECTORY / "domain")


def test_the_printing_domain_imports_no_framework_client_driver_or_route():
    found = [
        path.name
        for path in modules_in(PRINTING_DIRECTORY / "domain")
        if imports_any(parse_module(path), FORBIDDEN_FOR_A_DOMAIN)
    ]
    assert found == []


def test_the_printing_domain_imports_only_itself_and_the_contracts_of_other_contexts():
    allowed = ("app.printing.domain", "app.spools.contracts", "app.shared.domain")
    found = {
        name
        for path in modules_in(PRINTING_DIRECTORY / "domain")
        for name in imported_names(parse_module(path))
        if is_inside(name, "app") and not any(is_inside(name, ok) for ok in allowed)
    }
    assert found == set()


def test_the_printing_application_has_modules():
    assert modules_in(PRINTING_DIRECTORY / "application")


def test_the_printing_application_imports_no_framework_client_driver_or_adapter():
    forbidden = (*FORBIDDEN_FOR_A_DOMAIN, "app.printing.infrastructure", "app.printing.interface")
    found = [
        path.name
        for path in modules_in(PRINTING_DIRECTORY / "application")
        if imports_any(parse_module(path), forbidden)
    ]
    assert found == []


def test_only_the_contracts_and_the_composition_of_printing_are_imported_from_outside_the_context():
    allowed = ("app.printing.contracts", "app.printing.composition")
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if PRINTING_DIRECTORY not in path.parents
        and any(
            is_inside(name, "app.printing") and not any(is_inside(name, ok) for ok in allowed)
            for name in imported_names(parse_module(path))
        )
    }
    assert found == set()


def test_the_printing_interface_and_infrastructure_do_not_import_each_other():
    interface = [
        path.name
        for path in modules_in(PRINTING_DIRECTORY / "interface")
        if imports_any(parse_module(path), ("app.printing.infrastructure", "aiosqlite", "sqlite3"))
    ]
    infrastructure = [
        path.name
        for path in modules_in(PRINTING_DIRECTORY / "infrastructure")
        if imports_any(parse_module(path), ("app.printing.interface", "fastapi"))
    ]
    assert (interface, infrastructure) == ([], [])


def test_the_file_library_no_longer_lives_at_the_top_of_the_app_or_in_the_routes():
    old = ("gcode_meta", "gcode_thumbnail", "gcode_upload", "thumbnail", "upload_limits", "chunk_reaper")
    assert [name for name in old if (APP_DIRECTORY / f"{name}.py").exists()] == []
    names = {path.name for path in route_files()}
    assert names & {"files.py", "chunks.py", "thumbnail_cache.py"} == set()
    assert {path.name for path in modules_in(PRINTING_DIRECTORY / "interface")} >= {
        "chunk_routes.py",
        "dependencies.py",
        "file_routes.py",
    }


def test_the_live_printer_state_lives_in_the_printing_context():
    assert not (APP_DIRECTORY / "print_progress.py").exists()
    assert {path.name for path in modules_in(PRINTING_DIRECTORY / "domain")} >= {
        "print_progress.py",
        "printer_state.py",
    }
    assert {path.name for path in modules_in(PRINTING_DIRECTORY / "application")} >= {
        "printer_state_poller.py",
        "printer_state_tracker.py",
    }


def test_the_server_sent_events_module_holds_only_the_hub():
    tree = parse_module(APP_DIRECTORY / "server_sent_events.py")
    assert not imports_any(tree, ("app",))
    definitions = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    assert [node.name for node in tree.body if isinstance(node, definitions)] == ["SSEHub"]


def test_the_printing_contracts_publish_only_names_that_code_outside_the_context_imports():
    outside = [path for path in app_module_paths() if PRINTING_DIRECTORY not in path.parents]
    imported = names_imported_from("app.printing.contracts", outside + modules_in(TESTS_DIRECTORY))
    assert set(printing_contracts.__all__) - imported == set()


TESTS_DIRECTORY = APP_DIRECTORY.parent / "tests"


def names_imported_from(module: str, paths: list[Path]) -> set[str]:
    prefix = f"{module}."
    return {
        name.removeprefix(prefix)
        for path in paths
        for name in imported_names(parse_module(path))
        if name.startswith(prefix)
    }


def test_the_health_contracts_publish_only_names_that_code_outside_the_context_imports():
    outside = [path for path in app_module_paths() if HEALTH_DIRECTORY not in path.parents]
    imported = names_imported_from("app.health.contracts", outside + modules_in(TESTS_DIRECTORY))
    assert set(health_contracts.__all__) - imported == set()


def test_the_history_and_print_routes_live_in_the_interface_of_printing():
    assert {path.name for path in route_files()} & {"history.py", "prints.py"} == set()
    assert {path.name for path in modules_in(PRINTING_DIRECTORY / "interface")} >= {
        "history_routes.py",
        "print_routes.py",
    }


def test_the_recorder_lives_in_the_printing_context():
    assert not (APP_DIRECTORY / "recorder.py").exists()
    assert {path.name for path in modules_in(PRINTING_DIRECTORY / "domain")} >= {"print_costs.py"}
    assert {path.name for path in modules_in(PRINTING_DIRECTORY / "application")} >= {
        "cost_recording.py",
        "history_reconciler.py",
        "print_recorder.py",
        "webcam_snapshot.py",
    }
    assert "history_events.py" in {path.name for path in modules_in(PRINTING_DIRECTORY / "interface")}


# The shared kernel: what two or more contexts need. It holds no I/O and knows no context, platform or framework.
SHARED_DIRECTORY = APP_DIRECTORY / "shared"
ALLOWED_IMPORTS_OF_THE_SHARED_KERNEL = ("app.shared", "collections.abc", "dataclasses", "enum", "typing")
CONTEXT_DIRECTORIES = (
    CONTROL_DIRECTORY,
    HEALTH_DIRECTORY,
    POWER_DIRECTORY,
    PRINTING_DIRECTORY,
    PROJECTS_DIRECTORY,
    SPOOLS_DIRECTORY,
)
NAMES_OF_THE_SHARED_PORTS = (
    "BackgroundSpawner",
    "Cache",
    "CachePort",
    "Clock",
    "EventPublisher",
    "HistoryEvents",
    "PrintCache",
    "ProjectCache",
    "Sleep",
    "SpoolCache",
)


def context_module_paths() -> list[Path]:
    return [path for directory in CONTEXT_DIRECTORIES for path in modules_in(directory)]


def declared_names(tree: ast.Module) -> set[str]:
    """The classes and the module level aliases of a module."""
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    aliases = {
        target.id
        for node in tree.body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    return classes | aliases


def literal_strings(node: ast.AST) -> set[object]:
    if not isinstance(node, ast.Tuple | ast.Set | ast.List):
        return set()
    return {element.value for element in node.elts if isinstance(element, ast.Constant)}


def spells_the_busy_print_states(tree: ast.AST) -> bool:
    return any(literal_strings(node) == {"printing", "paused"} for node in ast.walk(tree))


def test_the_rules_see_a_declared_alias_and_the_busy_states_in_source_text():
    tree = ast.parse('Sleep = object\nclass Cache: ...\nSTATES = frozenset({"paused", "printing"})\n')
    assert declared_names(tree) == {"Sleep", "Cache", "STATES"}
    assert spells_the_busy_print_states(tree)
    assert not spells_the_busy_print_states(ast.parse('STATES = ("printing", "complete")'))


def test_the_shared_kernel_holds_the_print_state_and_the_ports():
    paths = {str(path.relative_to(SHARED_DIRECTORY)) for path in modules_in(SHARED_DIRECTORY)}
    assert paths >= {"application/ports.py", "domain/print_state.py"}


def test_the_shared_kernel_imports_no_io_context_platform_or_framework():
    found = {
        node.module if isinstance(node, ast.ImportFrom) else alias.name
        for path in modules_in(SHARED_DIRECTORY)
        for node in ast.walk(parse_module(path))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    }
    assert [name for name in found if not any(is_inside(name, ok) for ok in ALLOWED_IMPORTS_OF_THE_SHARED_KERNEL)] == []


def test_the_shared_domain_does_not_import_the_shared_application():
    found = [
        path.name
        for path in modules_in(SHARED_DIRECTORY / "domain")
        if imports_any(parse_module(path), ("app.shared.application",))
    ]
    assert found == []


def test_no_context_declares_its_own_copy_of_a_shared_port():
    found = {
        f"{path.relative_to(APP_DIRECTORY)}: {name}"
        for path in [*context_module_paths(), APP_DIRECTORY / "ports.py"]
        for name in declared_names(parse_module(path)) & set(NAMES_OF_THE_SHARED_PORTS)
    }
    assert found == set()


def test_no_context_spells_out_the_busy_print_states_itself():
    found = [
        str(path.relative_to(APP_DIRECTORY))
        for path in context_module_paths()
        if spells_the_busy_print_states(parse_module(path))
    ]
    assert found == []


def test_every_name_of_the_shared_kernel_has_two_or_more_users():
    users = [*context_module_paths(), *route_files()]
    for module in ("app.shared.application.ports", "app.shared.domain.print_state"):
        path = APP_DIRECTORY.parent / f"{module.replace('.', '/')}.py"
        for name in declared_names(parse_module(path)):
            areas = {
                user.relative_to(APP_DIRECTORY).parts[0]
                for user in users
                if f"{module}.{name}" in imported_names(parse_module(user))
            }
            assert len(areas) >= 2, f"{module}.{name} is used by {areas or 'nobody'}"


# Bootstrap is the composition root: it sees every composition, and the app above it is only the entry module.
# These modules name the class of the settings in a type; nothing else of bootstrap is imported from outside.
MODULES_THAT_NAME_THE_SETTINGS_CLASS = {
    "control/interface/switch_power_for_print.py",
    "home_assistant.py",
    "power/interface/switch_routes.py",
    "printing/interface/dependencies.py",
    "routes/dependencies.py",
}
ENTRY_MODULE = "main.py"
SETTINGS_CLASS_IMPORTS = {"app.bootstrap.settings", "app.bootstrap.settings.Settings"}


def imports_of_a_package(tree: ast.AST, package: str) -> set[str]:
    return {name for name in imported_names(tree) if is_inside(name, package)}


def test_the_composition_root_lives_in_bootstrap():
    names = {path.name for path in modules_in(BOOTSTRAP_DIRECTORY)}
    assert names >= {"app_factory.py", "background.py", "lifespan.py", "services.py", "settings.py", "static_site.py"}
    assert [name for name in ("config.py", "services.py") if (APP_DIRECTORY / name).exists()] == []


def test_outside_bootstrap_only_the_entry_module_and_the_settings_types_import_it():
    found = {
        str(path.relative_to(APP_DIRECTORY))
        for path in app_module_paths()
        if BOOTSTRAP_DIRECTORY not in path.parents and imports_of_a_package(parse_module(path), "app.bootstrap")
    }
    assert found == MODULES_THAT_NAME_THE_SETTINGS_CLASS | {ENTRY_MODULE}


def test_a_module_that_names_the_settings_class_imports_nothing_else_of_bootstrap():
    for name in MODULES_THAT_NAME_THE_SETTINGS_CLASS:
        found = imports_of_a_package(parse_module(APP_DIRECTORY / name), "app.bootstrap")
        assert found == SETTINGS_CLASS_IMPORTS, name


def test_the_entry_module_only_builds_the_app():
    tree = parse_module(APP_DIRECTORY / ENTRY_MODULE)
    definitions = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    assert [node.name for node in tree.body if isinstance(node, definitions)] == []
    assert imports_of_a_package(tree, "app") == {
        "app.bootstrap.app_factory",
        "app.bootstrap.app_factory.create_app",
    }


def test_no_module_of_the_app_imports_the_entry_module():
    found = [path.name for path in app_module_paths() if imports_any(parse_module(path), ("app.main",))]
    assert found == []
