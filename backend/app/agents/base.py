"""The Specialist interface. Every specialist honours this one method."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.models import Ticket, TriageResult


@runtime_checkable
class Specialist(Protocol):
    def handle(self, ticket: Ticket) -> TriageResult:
        """Make a deterministic resolve/escalate decision for one ticket."""
