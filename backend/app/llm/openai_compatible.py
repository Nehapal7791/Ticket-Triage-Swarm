"""LangChain-backed provider. One adapter for every OpenAI-compatible endpoint:
Grok, OpenAI, Ollama -- they differ only by base_url / api_key / model.

We use LangChain here (ChatOpenAI + ChatPromptTemplate) for the AI calls, kept
behind our own `LLMProvider` interface so the agents stay framework-agnostic and
a provider can be swapped by configuration alone.
"""
from __future__ import annotations

import json
import time

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from openai import OpenAIError
from pydantic import SecretStr

from app.errors import ProviderUnavailableError
from app.llm.provider import LLMResponse, LLMStats

_PROMPT = ChatPromptTemplate.from_messages([("system", "{system}"), ("user", "{user}")])


def _extract_json(text: str) -> dict:
    """Parse JSON even if the model wrapped it in prose.

    Uses raw_decode from the first "{", so it correctly handles nested objects
    and ignores any trailing prose (which a greedy regex would over-capture).
    """
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start != -1:
            obj, _ = json.JSONDecoder().raw_decode(text[start:])
            return obj
        raise


class OpenAICompatibleProvider:
    def __init__(self, name: str, base_url: str, api_key: str, model: str,
                 timeout: int = 20, max_retries: int = 2) -> None:
        self.name = name
        self.model = model
        self._chat = ChatOpenAI(model=model, base_url=base_url, api_key=SecretStr(api_key),
                                timeout=timeout, max_retries=max_retries, temperature=0)
        self.stats = LLMStats()

    def _invoke(self, system: str, user: str, json_mode: bool) -> tuple[str, int, int]:
        chat = self._chat.bind(response_format={"type": "json_object"}) if json_mode else self._chat
        chain = _PROMPT | chat
        started = time.perf_counter()
        try:
            message = chain.invoke({"system": system, "user": user})
        except OpenAIError as exc:  # network/timeout/auth -> systemic failure
            raise ProviderUnavailableError(
                "The language model is temporarily unavailable. Please try again."
            ) from exc
        latency_ms = int((time.perf_counter() - started) * 1000)
        usage = getattr(message, "usage_metadata", None)
        tokens = int(usage.get("total_tokens", 0) or 0) if usage else 0
        text = message.content if isinstance(message.content, str) else str(message.content)
        self.stats.calls += 1
        self.stats.tokens += tokens
        self.stats.latency_ms += latency_ms
        return text, tokens, latency_ms

    def complete(self, system: str, user: str) -> LLMResponse:
        text, tokens, latency = self._invoke(system, user, json_mode=False)
        return LLMResponse(text=text.strip(), tokens=tokens, latency_ms=latency)

    def complete_json(self, system: str, user: str) -> dict:
        text, _, _ = self._invoke(system, user, json_mode=True)
        return _extract_json(text)

    def snapshot(self) -> LLMStats:
        return LLMStats(self.stats.calls, self.stats.tokens, self.stats.latency_ms)
