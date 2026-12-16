from app.health.application.host_reader import read_host
from tests.health.health_fakes import ScriptedHost, SilentHost


async def test_a_host_that_answers_nothing_is_not_reachable_and_has_no_objects():
    assert await read_host(SilentHost()) == {"objects": {}, "reachable": False}


async def test_the_readings_hold_each_answer_and_only_the_objects_that_can_be_shown():
    host = ScriptedHost(
        {
            "/machine/system_info": {"system_info": {"cpu_info": {}}},
            "/server/info": {"klippy_state": "ready"},
            "/printer/objects/list": {"objects": ["mcu", "gcode_macro PARK"]},
            "/printer/objects/query": {"status": {"mcu": {"mcu_version": "v3"}}},
        }
    )
    assert await read_host(host) == {
        "system_info": {"cpu_info": {}},
        "server_info": {"klippy_state": "ready"},
        "objects": {"mcu": {"mcu_version": "v3"}},
        "reachable": True,
    }
    assert ("/printer/objects/query", {"mcu": ""}) in host.asked


async def test_a_host_without_a_list_of_objects_is_not_asked_for_objects():
    host = ScriptedHost({"/server/info": {}})
    assert (await read_host(host))["objects"] == {}
    assert "/printer/objects/query" not in [path for path, _params in host.asked]
