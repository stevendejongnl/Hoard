from app.bootstrap.event_stream import event_stream, stream
from app.server_sent_events import SSEHub


class FakeRequest:
    def __init__(self, disconnect_answers: list[bool]):
        self.disconnect_answers = disconnect_answers

    async def is_disconnected(self) -> bool:
        return self.disconnect_answers.pop(0)


async def test_event_stream_yields_queued_messages_until_the_client_disconnects():
    event_hub = SSEHub()
    event_hub._cache = {"temps": {"a": 1}, "power": {"b": 2}}
    messages = [message async for message in event_stream(FakeRequest([False, False, True]), event_hub)]
    assert messages == ['event: temps\ndata: {"a": 1}\n\n', 'event: power\ndata: {"b": 2}\n\n']


async def test_event_stream_unsubscribes_the_queue_when_it_ends():
    event_hub = SSEHub()
    async for _ in event_stream(FakeRequest([False, True]), event_hub, ping_seconds=0.01):
        assert event_hub.client_count == 1
    assert event_hub.client_count == 0


async def test_a_stream_that_is_never_read_does_not_subscribe():
    event_hub = SSEHub()
    await stream(FakeRequest([True]), event_hub)
    assert event_hub.client_count == 0


async def test_a_slow_client_keeps_only_the_newest_messages():
    event_hub = SSEHub(queue_size=2)
    queue = event_hub.subscribe()
    for number in range(3):
        await event_hub.broadcast("temps", {"number": number})
    assert queue.qsize() == 2
    assert '"number": 1' in queue.get_nowait()
    assert '"number": 2' in queue.get_nowait()


async def test_a_quiet_stream_sends_a_ping_so_the_connection_stays_open():
    event_hub = SSEHub()
    messages = [m async for m in event_stream(FakeRequest([False, False, True]), event_hub, ping_seconds=0.01)]
    assert messages == [": ping\n\n", ": ping\n\n"]
