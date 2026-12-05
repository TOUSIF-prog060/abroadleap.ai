"""Shared HTTPS client for the AI provider.

A new httpx client per call means a new TCP + TLS handshake to api.openai.com on every tutor reply and every
search query (roughly 150-400 ms each, more from far away). One pooled keep-alive client per event loop reuses
the open connection instead; the startup health check warms it."""
from __future__ import annotations

import asyncio

import httpx

_clients: dict[int, httpx.AsyncClient] = {}


def client() -> httpx.AsyncClient:
    """The pooled client for the running event loop (connections can't be shared across loops)."""
    key = id(asyncio.get_running_loop())
    c = _clients.get(key)
    if c is None or c.is_closed:
        c = httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=10.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20, keepalive_expiry=120),
        )
        _clients[key] = c
    return c
