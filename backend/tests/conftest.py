"""Shared test fixtures. The FakeLLMProvider is Dependency Inversion in action:
every agent takes an LLMProvider, so tests hand it a fake and assert on the
*code's* decision -- no network, no key."""
from __future__ import annotations

import pytest

from app.data.repository import DataRepository
from app.llm.provider import LLMResponse, LLMStats


class FakeLLMProvider:
    name = "fake"
    model = "fake"

    def __init__(self, text: str = "phrased text", json_value: dict | None = None,
                 raises: bool = False) -> None:
        self._text = text
        self._json = json_value or {}
        self._raises = raises
        self.stats = LLMStats()

    def complete(self, system: str, user: str) -> LLMResponse:
        if self._raises:
            raise RuntimeError("LLM down")
        self.stats.calls += 1
        return LLMResponse(text=self._text)

    def complete_json(self, system: str, user: str) -> dict:
        if self._raises:
            raise RuntimeError("LLM down")
        self.stats.calls += 1
        return self._json

    def snapshot(self) -> LLMStats:
        return LLMStats(self.stats.calls, self.stats.tokens, self.stats.latency_ms)


class KeywordFakeLLM:
    """Offline stand-in for a real LLM, used ONLY in tests so the batch/API tests
    run without a network model. It classifies by keyword and echoes phrasing.
    This is a TEST DOUBLE -- the app itself always uses a real provider."""

    name = "fake"
    model = "fake"
    _RETENTION = ("cancel", "switch", "leav", "competitor", "provider", "carrier", "moving")
    _BILLING = ("bill", "charge", "charged", "invoice", "refund")
    _NETWORK = ("wifi", "internet", "signal", "router", "slow", "drop", "outage",
                "connection", "load", "light", "down")

    def __init__(self) -> None:
        self.stats = LLMStats()

    def complete(self, system: str, user: str) -> LLMResponse:
        self.stats.calls += 1
        return LLMResponse(text=user.strip())

    def complete_json(self, system: str, user: str) -> dict:
        self.stats.calls += 1
        text = user.lower()
        if any(k in text for k in self._RETENTION):
            return {"category": "retention"}
        if any(k in text for k in self._BILLING):
            return {"category": "billing"}
        if any(k in text for k in self._NETWORK):
            return {"category": "network"}
        return {"category": "billing"}

    def snapshot(self) -> LLMStats:
        return LLMStats(self.stats.calls, self.stats.tokens, self.stats.latency_ms)


class ListAuditSink:
    def __init__(self) -> None:
        self.records: list = []

    def write(self, record) -> None:
        self.records.append(record)


@pytest.fixture
def repo() -> DataRepository:
    return DataRepository()


@pytest.fixture
def ticket_factory():
    from app.models import Ticket

    def make(customer_id: str, description: str = "test", ticket_id: str = "T000") -> Ticket:
        return Ticket(ticket_id=ticket_id, customer_id=customer_id, description=description)

    return make
