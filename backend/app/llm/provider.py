"""The LLM interface every agent depends on (Dependency Inversion).

Agents never construct a concrete provider; one is injected. This is what makes
the whole system testable with a fake, offline.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass
class LLMStats:
    """Cumulative usage counters, snapshotted per ticket for the audit trail."""

    calls: int = 0
    tokens: int = 0
    latency_ms: int = 0


@dataclass
class LLMResponse:
    text: str
    tokens: int = 0
    latency_ms: int = 0


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str) -> LLMResponse:
        """Free-text completion, used only to phrase already-decided answers."""

    def complete_json(self, system: str, user: str) -> dict:
        """Structured completion, used by the supervisor to classify."""

    def snapshot(self) -> LLMStats:
        """A copy of the cumulative usage counters."""
