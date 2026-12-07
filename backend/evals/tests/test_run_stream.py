import asyncio
import json

from app import main as main_module
from app.streaming import event_bus


def test_quiet_stream_sends_keepalives_and_still_delivers_events(monkeypatch):
    """Cloudflare closes a stream that is silent for ~100 s, so a quiet run must keep sending something."""
    monkeypatch.setattr(main_module, "SSE_KEEPALIVE_SECONDS", 0.05)

    async def read_stream():
        event_bus.create_channel("keepalive-run")
        response = await main_module.stream_run("keepalive-run")
        frames = response.body_iterator
        assert await anext(frames) == ": keepalive\n\n"

        event_bus.publish("keepalive-run", {"type": "node_started", "node": "planner"})
        event_bus.close_channel("keepalive-run")
        return [frame async for frame in frames if frame.startswith("data:")]

    data = [json.loads(frame[5:]) for frame in asyncio.run(read_stream())]
    assert [event["type"] for event in data] == ["node_started", "done"]
