import json

from app.server_sent_events import SSEHub


def parse(message: str) -> tuple[str, dict]:
    event_line, data_line, _ = message.split("\n", 2)
    return event_line.removeprefix("event: "), json.loads(data_line.removeprefix("data: "))


async def test_every_subscriber_receives_a_broadcast():
    hub = SSEHub()
    first, second = hub.subscribe(), hub.subscribe()
    await hub.broadcast("temps", {"bed": 60})
    assert parse(first.get_nowait()) == ("temps", {"bed": 60})
    assert parse(second.get_nowait()) == ("temps", {"bed": 60})


async def test_a_new_subscriber_gets_the_last_value_of_each_event_at_once():
    hub = SSEHub()
    await hub.broadcast("temps", {"bed": 50})
    await hub.broadcast("temps", {"bed": 60})
    await hub.broadcast("power", {"switch": "on"})
    late = hub.subscribe()
    replayed = [parse(late.get_nowait()) for _ in range(late.qsize())]
    assert replayed == [("temps", {"bed": 60}), ("power", {"switch": "on"})]


async def test_an_unsubscribed_client_receives_nothing_more_and_is_not_counted():
    hub = SSEHub()
    leaving, staying = hub.subscribe(), hub.subscribe()
    hub.unsubscribe(leaving)
    await hub.broadcast("temps", {"bed": 60})
    assert leaving.empty()
    assert staying.qsize() == 1
    assert hub.client_count == 1


async def test_unsubscribing_a_client_that_is_not_subscribed_changes_nothing():
    hub = SSEHub()
    staying = hub.subscribe()
    hub.unsubscribe(SSEHub().subscribe())
    assert hub.client_count == 1
    hub.unsubscribe(staying)


async def test_the_last_value_of_an_event_is_kept_and_is_empty_for_an_unknown_event():
    hub = SSEHub()
    await hub.broadcast("temps", {"bed": 60})
    assert hub.last_value("temps") == {"bed": 60}
    assert hub.last_value("never-sent") == {}
