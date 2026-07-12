"""Domain models -- the shared vocabulary, validated at the boundary."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, field_validator


class Category(str, Enum):
    billing = "billing"
    network = "network"
    retention = "retention"


class Status(str, Enum):
    resolved = "resolved"
    escalated = "escalated"


class Ticket(BaseModel):
    ticket_id: str
    customer_id: str
    description: str = Field(min_length=1)

    @field_validator("description")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("description must not be empty")
        return v


class TriageResult(BaseModel):
    ticket_id: str
    customer_id: str
    category: Category
    status: Status
    rationale: str
    # Deterministic evidence behind the decision (drives the audit trail).
    evidence: dict[str, object] = Field(default_factory=dict)


class Summary(BaseModel):
    total: int
    resolved: int
    escalated: int
    # {"billing": {"resolved": 3, "escalated": 2}, ...}
    by_category: dict[str, dict[str, int]]


class BatchReport(BaseModel):
    results: list[TriageResult]
    summary: Summary
