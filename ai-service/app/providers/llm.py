"""LLM provider abstraction (the "AI gateway").

Providers
---------
* openai  - OpenAI API (ChatGPT models). Needs OPENAI_API_KEY. Default.
* offline - deterministic, rule/template based. Used automatically when no key is set or the API is
            unreachable, so the product never shows an error screen. Every engine supplies an offline
            fallback for its task.

All engines talk to `get_llm()` only, so swapping providers never touches tutor code."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable


from ..config import settings
from .. import db
from . import http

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
        # Spoken replies skip the typing effect: the voice needs whole sentences as fast as possible
        # (on Windows each tiny sleep costs ~15 ms, which added ~0.5 s before the teacher started talking).
        delay = 0 if (req.task or "").startswith("speaking") else self.delay_s
        for piece in re.findall(r"\S+\s*|\s+", text):
            yield piece
            if delay:
                await asyncio.sleep(delay)


REASONING_PREFIXES = ("gpt-5", "o1", "o3", "o4")


def is_reasoning_model(model: str) -> bool:
    return model.lower().startswith(REASONING_PREFIXES)


def build_chat_payload(model: str, req: "LLMRequest") -> dict[str, Any]:
    """Chat Completions body. Reasoning models reject `temperature` and spend hidden tokens on thinking,
    so they get `reasoning_effort` and a larger completion budget instead."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": req.messages,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if is_reasoning_model(model):
        payload["reasoning_effort"] = settings.reasoning_effort
        payload["max_completion_tokens"] = req.max_tokens + 1500
    else:
        payload["temperature"] = req.temperature
        payload["max_completion_tokens"] = req.max_tokens
    if req.json_mode:
        payload["response_format"] = {"type": "json_object"}
    return payload


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, base_url: str, api_key: str, model: str, background_model: str = ""):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.background_model = background_model or model
        self.last_error = ""

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    async def health(self) -> bool:
        """Checks the key works AND the configured model is available to it."""
        try:
            r = await http.client().get(f"{self.base_url}/models/{self.model}", headers=self._headers(), timeout=8)
            if r.status_code == 200:
                return True
            self.last_error = {401: "invalid OPENAI_API_KEY", 404: f"model '{self.model}' not available to this key",
                               429: "quota/rate limit reached"}.get(r.status_code, f"HTTP {r.status_code}")
        except Exception as exc:
            self.last_error = f"cannot reach OpenAI ({type(exc).__name__})"
        return False

    async def stream(self, req: LLMRequest, stats: StreamStats) -> AsyncIterator[str]:
        model = self.background_model if req.task in BACKGROUND_TASKS else self.model
        stats.model = model
        payload = build_chat_payload(model, req)
        async with http.client().stream(
            "POST", f"{self.base_url}/chat/completions", json=payload, headers=self._headers(),
            timeout=settings.llm_timeout_s,
        ) as r:
            if r.status_code >= 400:
                body = (await r.aread()).decode("utf-8", "replace")[:300]
                raise RuntimeError(f"OpenAI HTTP {r.status_code}: {body}")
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

BACKGROUND_TASKS = {"extract_errors", "generate_drills"}

_active: LLMProvider = OfflineProvider()
_offline = OfflineProvider()
status_note = ""  # why we are offline (shown in /v1/health)


async def resolve_llm() -> LLMProvider:
    """Pick the provider at startup (and on /v1/admin/providers/refresh)."""
    global _active, status_note
    choice = settings.llm_provider.lower()
    status_note = ""
    if choice == "openai":
        if not settings.openai_api_key:
            status_note = "OPENAI_API_KEY is not set: running offline (rules + templates)"
        else:
            provider = OpenAIProvider(settings.openai_base_url, settings.openai_api_key, settings.openai_model,
                                      settings.openai_model_background)
            if await provider.health():
                _active = provider
                log.info("LLM provider: openai (%s)", provider.model)
                return _active
            status_note = f"OpenAI not usable ({provider.last_error}): running offline"
        log.warning(status_note)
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
