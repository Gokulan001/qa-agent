import asyncio
import json


# ---------------------------------------------------------------------------
# In-memory event bus — one asyncio.Queue per active run.
#
# Lifecycle:
#   1. create_channel(run_id)  — called by service.py when a run starts
#   2. publish(run_id, event)  — called by any node to push an event
#   3. get_channel(run_id)     — called by the SSE endpoint to read events
#   4. close_channel(run_id)   — called when run finishes; sends "done" sentinel
#
# Event shape:
#   { "type": "node_started",  "node": "planner" }
#   { "type": "node_finished", "node": "planner" }
#   { "type": "step_started",  "step": 2, "action": "login" }
#   { "type": "step_finished", "step": 2, "action": "login", "status": "PASSED" }
#   { "type": "done" }   ← sentinel — SSE endpoint stops after this
# -----------------------------------------------------------------------------


_channels: dict[str, asyncio.Queue] = {}


def create_channel(run_id: str) -> None:
  if run_id in _channels:
    print(f"[EventBus] WARNING: channel for {run_id} already exists — replacing")

  _channels[run_id] = asyncio.Queue()
  print(f"[EventBus] Channel created for run {run_id}. Active channels: {list(_channels.keys())}")


def get_channel(run_id: str) -> asyncio.Queue | None:
  channel = _channels.get(run_id)

  if channel is None:
    print(f"[EventBus] WARNING: get_channel called for unknown run {run_id}")

  return channel


def publish(run_id: str, event: dict) -> None:
  channel = _channels.get(run_id)

  if channel is None:
    print(f"[EventBus] WARNING: publish called for unknown run {run_id} — event dropped: {event}")
    return

  channel.put_nowait(event)
  print(f"[EventBus] Published to {run_id}: {json.dumps(event)}")


def close_channel(run_id: str) -> None:
  channel = _channels.get(run_id)

  if channel is None:
    print(f"[EventBus] WARNING: close_channel called for unknown run {run_id} — nothing to close")
    return
  
  channel.put_nowait({"type": "done"})
  del _channels[run_id]
  print(f"[EventBus] Channel closed for run {run_id}. Remaining channels: {list(_channels.keys())}")