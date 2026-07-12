"""Network specialist. Pure keyword lookup -- no LLM needed (the fix text is
already customer-ready)."""
from __future__ import annotations

import re

from app.data.repository import DataRepository
from app.models import Category, Status, Ticket, TriageResult


class NetworkSpecialist:
    category = Category.network

    def __init__(self, repo: DataRepository) -> None:
        self._repo = repo

    def handle(self, ticket: Ticket) -> TriageResult:
        text = ticket.description.lower()
        # Longest keyword first, so a specific phrase like "no signal" wins over
        # a shorter one it contains (e.g. "signal") if both were ever present.
        fixes = sorted(self._repo.get_network_fixes(), key=lambda f: len(f.issue_keyword), reverse=True)
        for fix in fixes:
            # Whole-word match so "slow" doesn't fire on "slowly", etc.
            if re.search(rf"\b{re.escape(fix.issue_keyword.lower())}\b", text):
                return TriageResult(
                    ticket_id=ticket.ticket_id, customer_id=ticket.customer_id,
                    category=Category.network, status=Status.resolved,
                    rationale=fix.fix_step, evidence={"matched_keyword": fix.issue_keyword},
                )
        return TriageResult(
            ticket_id=ticket.ticket_id, customer_id=ticket.customer_id,
            category=Category.network, status=Status.escalated,
            rationale="no matching known fix", evidence={"matched_keyword": None},
        )
