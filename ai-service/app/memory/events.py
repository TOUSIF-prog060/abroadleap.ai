"""Real-time Learner Memory events (in-process pub/sub).

Every write to a learner's memory publishes an event; the UI subscribes via
GET /v1/memory/{student_id}/stream (Server-Sent Events) and updates instantly.

Prototype: one process, so a dict of asyncio queues is enough.
Production (several workers/pods): swap `publish` for Redis Pub/Sub (channel = f"mem:{tenant}:{student}")
and have each SSE connection subscribe there. The public functions stay the same."""
from __future__ import annotations

import asyncio
import threading
from typing import Any

_lock = threading.Lock()
_subs: dict[tuple[str, str], set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = {}


def subscribe(tenant_id: str, student_id: str) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    loop = asyncio.get_running_loop()
    with _lock:
        _subs.setdefault((tenant_id, student_id), set()).add((loop, q))
    return q


def unsubscribe(tenant_id: str, student_id: str, q: asyncio.Queue) -> None:
    with _lock:
        subs = _subs.get((tenant_id, student_id), set())
        for item in [s for s in subs if s[1] is q]:
            subs.discard(item)
        if not subs:
            _subs.pop((tenant_id, student_id), None)


def _safe_put(q: asyncio.Queue, event: dict[str, Any]) -> None:
    if q.full():  # slow consumer: drop the oldest event rather than block writers
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(event)


def publish(tenant_id: str, student_id: str, event: dict[str, Any]) -> None:
    """Thread-safe: callable from sync endpoints (threadpool) and from the event loop."""
    with _lock:
        targets = list(_subs.get((tenant_id, student_id), ()))
    for loop, q in targets:
        try:
            loop.call_soon_threadsafe(_safe_put, q, event)
        except RuntimeError:  # loop closed
            unsubscribe(tenant_id, student_id, q)


def subscriber_count() -> int:
    with _lock:
        return sum(len(v) for v in _subs.values())
