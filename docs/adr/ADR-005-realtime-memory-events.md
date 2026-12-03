# ADR-005 · Real-time memory via server-sent events and a pub/sub bus

**Status:** accepted · 2026-12-04

**Context.** A learner uses the web app, the phone and voice. Memory must update everywhere instantly, at scale.

**Decision.** Every memory write publishes an event (`memory/events.publish`). Clients subscribe with one SSE stream
per open memory screen (`GET /v1/memory/{student}/stream`) and refetch the profile on events (debounced). The prototype
bus is in-process (asyncio queues, thread-safe); production swaps the transport for Redis Pub/Sub with the same API.

**Why SSE, not WebSockets.** One-way server→client is all we need; SSE works through HTTP proxies, reconnects simply,
and is trivial to forward in the backend proxy. WebSockets would add a second protocol to secure and scale.

**Consequences.** + Live updates across devices and channels. + Bounded queues drop old events for slow clients
instead of blocking writers. − Needs Redis once there is more than one worker.
