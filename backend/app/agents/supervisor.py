"""Supervisor: the ONLY place a ticket is classified.

One LLM call returns strict JSON; we validate it against the Category enum. If
the model returns something invalid, a keyword fallback keeps the pipeline alive.
A total provider outage propagates (mapped to 503) -- that is systemic, not a
single bad response.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.llm.provider import LLMProvider
from app.models import Category

_SYSTEM = (
    "You route telecom support tickets. Reply with STRICT JSON only: "
    '{"category": "billing" | "network" | "retention"}. '
    "billing = charges/bills. network = wifi/internet/signal/router issues. "
    "retention = wants to cancel or switch provider."
)

_KEYWORDS: list[tuple[Category, tuple[str, ...]]] = [
    (Category.retention, ("cancel", "switch", "leav", "competitor", "provider", "carrier", "moving")),
    (Category.network, ("wifi", "internet", "signal", "router", "slow", "drop", "outage", "connection", "load", "light", "down")),
    (Category.billing, ("bill", "charge", "invoice", "refund")),
]


@dataclass
class Classification:
    category: Category
    method: str  # "llm" | "keyword_fallback"


class Supervisor:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    def classify(self, description: str) -> Classification:
        try:
            data = self._llm.complete_json(_SYSTEM, description)
            return Classification(Category(data["category"]), "llm")
        except (KeyError, ValueError, TypeError):
            # Malformed/unknown category -> degrade, don't crash the batch.
            return Classification(self._keyword_fallback(description), "keyword_fallback")

    @staticmethod
    def _keyword_fallback(description: str) -> Category:
        text = description.lower()
        for category, words in _KEYWORDS:
            if any(w in text for w in words):
                return category
        return Category.billing
