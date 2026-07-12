"""Audit trail -- the decision ledger.

Every automated decision is recorded with its evidence, so it is explainable and
reviewable later. `JsonlAuditSink` appends to a file; swap it for a DB-backed
sink with no orchestrator change (Strategy pattern).
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel


class AuditRecord(BaseModel):
    audit_id: str
    ts: str
    request_id: str
    ticket_id: str
    customer_id: str
    category: str
    classified_by: str
    specialist: str
    status: str
    decision: dict[str, object]
    rationale: str
    llm: dict[str, object]
    total_latency_ms: int


class AuditSink(Protocol):
    def write(self, record: AuditRecord) -> None: ...


class JsonlAuditSink:
    """Append-only JSON-lines file. Immutable by convention."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, record: AuditRecord) -> None:
        with self._path.open("a", encoding="utf-8") as f:
            f.write(record.model_dump_json() + "\n")


class NullAuditSink:
    """No-op sink, used in tests that don't assert on auditing."""

    def write(self, record: AuditRecord) -> None:  # noqa: D401
        return None
