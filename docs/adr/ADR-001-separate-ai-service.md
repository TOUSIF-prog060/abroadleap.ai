# ADR-001 · The AI layer is a separate service

**Status:** accepted · 2026-12-04

**Context.** Three people build the product: frontend (web + 2 mobile apps), backend (LMS/CRM), AI. The AI part has
different scaling (GPU/LLM latency), a different ecosystem (Python) and changes faster than the core platform.

**Decision.** Build the AI layer as an independent FastAPI service with its own database tables, exposed through a
versioned REST + SSE API (`/v1`). The main backend authenticates users and calls it server-to-server with identity headers.

**Consequences.** + Clear ownership, independent deploys, the AI can be demoed alone. + OpenAPI contract for the other teams.
− One more service to deploy and monitor. − Identity is trusted from the backend, so the service key must be protected.
