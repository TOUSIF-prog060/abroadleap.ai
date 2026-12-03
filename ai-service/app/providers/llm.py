"""LLM provider abstraction (the "AI gateway" of the prototype).

Providers
---------
* ollama            - free local models (default when Ollama is running). No API key.
* openai_compatible - any OpenAI-style endpoint: OpenAI, Groq, OpenRouter, LM Studio, vLLM.
* offline           - deterministic, rule/template based. Works with zero setup so the demo
                      never breaks. Every engine supplies an offline fallback for its task.

All engines talk to `get_llm()` only, so swapping providers never touches tutor code."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable

import httpx

from ..config import settings
from .. import db

log = logging.getLogger("leaptutor.llm")


@dataclass
class StreamStats:
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    first_token_ms: int = 0


@dataclass
class LLMRequest:
    messages: list[dict[str, str]]
    task: str                                   # tutor_reply | extract_errors | speaking_reply | ...
    temperature: float = 0.4
    max_tokens: int = 700
    json_mode: bool = False
    # Deterministic answer used by the offline provider (and as an emergency fallback).
    fallback: Callable[[], str] | None = None
    usage_ctx: dict[str, Any] = field(default_factory=dict)  # tenant_id, user_id, feature


class LLMProvider:
    name = "base"
    model = ""

    async def stream(self, req: LLMRequest, stats: StreamStats) -> AsyncIterator[str]:  # pragma: no cover
        raise NotImplementedError
        yield ""

    async def health(self) -> bool:
        return True


class OfflineProvider(LLMProvider):
    name = "offline"
    model = "rules-and-templates-v1"

    def __init__(self, delay_s: float = 0.006):
        self.delay_s = delay_s  # small delay so the UI streams like a real model; 0 for seeding/tests

    async def stream(self, req: LLMRequest, stats: StreamStats) -> AsyncIterator[str]:
        text = req.fallback() if req.fallback else "I'm running in offline mode and can't answer that yet."
        stats.output_tokens = len(text.split())
        # Stream word by word so the UI behaves exactly like a real model.
        for piece in re.findall(r"\S+\s*|\s+", text):
            yield piece
            if self.delay_s:
                await asyncio.sleep(self.delay_s)


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, url: str, model: str):
        self.url = url.rstrip("/")
        self.model = model

    async def health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                r = await client.get(f"{self.url}/api/tags")
                r.raise_for_status()
                names = {m.get("name", "") for m in r.json().get("models", [])}
                base = self.model.split(":")[0]
                return any(n == self.model or n.split(":")[0] == base for n in names)
        except Exception:
            return False

    async def stream(self, req: LLMRequest, stats: StreamStats) -> AsyncIterator[str]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": req.messages,
            "stream": True,
            "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
        }
        if req.json_mode:
            payload["format"] = "json"
        async with httpx.AsyncClient(timeout=settings.llm_timeout_s) as client:
            async with client.stream("POST", f"{self.url}/api/chat", json=payload) as r:
                r.raise_for_status()
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    piece = data.get("message", {}).get("content", "")
                    if piece:
                        yield piece
                    if data.get("done"):
                        stats.input_tokens = data.get("prompt_eval_count", 0) or 0
                        stats.output_tokens = data.get("eval_count", 0) or 0


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    async def health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self.base_url}/models", headers=self._headers())
                return r.status_code == 200
        except Exception:
            return False

    async def stream(self, req: LLMRequest, stats: StreamStats) -> AsyncIterator[str]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": req.messages,
            "stream": True,
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
            "stream_options": {"include_usage": True},
        }
        if req.json_mode:
            payload["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=settings.llm_timeout_s) as client:
            async with client.stream(
                "POST", f"{self.base_url}/chat/completions", json=payload, headers=self._headers()
            ) as r:
                r.raise_for_status()
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    obj = json.loads(data)
                    if obj.get("usage"):
                        stats.input_tokens = obj["usage"].get("prompt_tokens", 0)
                        stats.output_tokens = obj["usage"].get("completion_tokens", 0)
                    for choice in obj.get("choices", []):
                        piece = (choice.get("delta") or {}).get("content")
                        if piece:
                            yield piece


# ---------------------------------------------------------------------------
# Gateway: provider selection, fallback to offline, usage metering
# ---------------------------------------------------------------------------

_active: LLMProvider = OfflineProvider()
_offline = OfflineProvider()


async def resolve_llm() -> LLMProvider:
    """Pick the provider at startup (and on /v1/admin/providers/refresh)."""
    global _active
    choice = settings.llm_provider.lower()
    candidates: list[LLMProvider] = []
    if choice in ("auto", "ollama"):
        candidates.append(OllamaProvider(settings.ollama_url, settings.ollama_model))
    if choice in ("auto", "openai_compatible") and (settings.openai_api_key or choice == "openai_compatible"):
        candidates.append(
            OpenAICompatibleProvider(settings.openai_base_url, settings.openai_api_key, settings.openai_model)
        )
    for provider in candidates:
        if await provider.health():
            _active = provider
            log.info("LLM provider: %s (%s)", provider.name, provider.model)
            return _active
        log.warning("LLM provider %s (%s) not reachable", provider.name, provider.model)
    _active = _offline
    log.info("LLM provider: offline (rules + templates)")
    return _active


def get_llm() -> LLMProvider:
    return _active


def set_llm(provider: LLMProvider) -> None:
    """Testing hook."""
    global _active
    _active = provider


def _record_usage(req: LLMRequest, stats: StreamStats, status: str) -> None:
    ctx = req.usage_ctx
    if not ctx.get("tenant_id"):
        return
    db.execute(
        "INSERT INTO usage_events (tenant_id,user_id,feature,provider,model,input_tokens,output_tokens,"
        "latency_ms,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            ctx["tenant_id"], ctx.get("user_id"), ctx.get("feature", req.task), stats.provider, stats.model,
            stats.input_tokens, stats.output_tokens, stats.latency_ms, status, db.now(),
        ),
    )


async def stream_llm(req: LLMRequest, stats: StreamStats) -> AsyncIterator[str]:
    """Stream from the active provider. If it fails before the first token, fall back to offline."""
    provider = get_llm()
    started = time.perf_counter()
    got_token = False
    try:
        stats.provider, stats.model = provider.name, provider.model
        async for piece in provider.stream(req, stats):
            if not got_token:
                stats.first_token_ms = int((time.perf_counter() - started) * 1000)
                got_token = True
            yield piece
        stats.latency_ms = int((time.perf_counter() - started) * 1000)
        _record_usage(req, stats, "ok")
        return
    except Exception as exc:  # network error, model missing, timeout ...
        stats.latency_ms = int((time.perf_counter() - started) * 1000)
        _record_usage(req, stats, f"error:{type(exc).__name__}")
        if got_token:
            raise
        log.warning("Provider %s failed (%s); using offline fallback", provider.name, exc)
    stats.provider, stats.model = _offline.name, _offline.model
    async for piece in _offline.stream(req, stats):
        yield piece
    stats.latency_ms = int((time.perf_counter() - started) * 1000)
    _record_usage(req, stats, "fallback")


async def complete(req: LLMRequest) -> tuple[str, StreamStats]:
    stats = StreamStats()
    parts = [p async for p in stream_llm(req, stats)]
    return "".join(parts), stats


def parse_json_loose(text: str) -> Any:
    """Extract the first JSON object/array from model output (small local models add chatter)."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start = text.find(open_c)
        end = text.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


async def complete_json(req: LLMRequest) -> Any:
    req.json_mode = True
    text, _ = await complete(req)
    return parse_json_loose(text)
