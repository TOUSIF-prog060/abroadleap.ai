"""Health, provider status, usage metering, re-indexing."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from .. import __version__, db
from ..knowledge import ingest
from ..providers.embeddings import get_embedder, resolve_embeddings
from ..providers import llm as llm_module
from ..providers.llm import get_llm, resolve_llm
from ..security import Identity, get_identity, require_staff

router = APIRouter(prefix="/v1", tags=["Admin & health"])


def _providers() -> dict:
    llm, emb = get_llm(), get_embedder()
    return {
        "llm": {"provider": llm.name, "model": llm.model},
        "embeddings": {"provider": emb.name, "model": emb.model},
        "mode": "offline (no AI model connected)" if llm.name == "offline" else "live model",
        "note": llm_module.status_note,
    }


@router.get("/health", summary="Liveness + which AI providers are active (no auth)")
def health():
    return {"status": "ok", "service": "leaptutor-ai", "version": __version__, **_providers()}


@router.post("/admin/providers/refresh", summary="Re-detect providers (e.g. after adding OPENAI_API_KEY)")
async def refresh(identity: Identity = Depends(get_identity)):
    require_staff(identity)
    await resolve_llm()
    await resolve_embeddings()
    return _providers()


@router.post("/admin/reindex/{tutor_id}", summary="Re-embed a tutor's chunks with the current embedding provider")
async def reindex(tutor_id: str, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    n = await ingest.reindex_tutor(identity.tenant_id, tutor_id)
    return {"reindexed_chunks": n, "embed_model": get_embedder().model_id}


@router.get("/admin/usage", summary="AI usage by feature and provider (tenant)")
def usage(days: int = 30, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    since = db.now() - days * 86400
    return db.query(
        "SELECT feature, provider, model, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens, "
        "SUM(output_tokens) AS output_tokens, CAST(AVG(latency_ms) AS INTEGER) AS avg_latency_ms, "
        "SUM(CASE WHEN status!='ok' THEN 1 ELSE 0 END) AS non_ok "
        "FROM usage_events WHERE tenant_id=? AND created_at>? GROUP BY feature, provider, model ORDER BY calls DESC",
        (identity.tenant_id, since),
    )
