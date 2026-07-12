"""Billing specialist.

The DECISION is pure arithmetic: compare this month's total bill against the
average of the prior months, then check whether a single line item explains the
increase. The LLM is used ONLY to phrase the explanation we already computed.
"""
from __future__ import annotations

import logging

from app.data.repository import DataRepository
from app.llm.provider import LLMProvider
from app.models import Category, Status, Ticket, TriageResult

logger = logging.getLogger("agents.billing")

_LINE_ITEMS = {"roaming_charge": "a roaming charge", "plan_cost": "a plan change"}
_PHRASE_SYSTEM = "Rephrase this billing explanation for a customer in one warm, clear sentence. Keep the numbers."


class BillingSpecialist:
    category = Category.billing

    def __init__(self, repo: DataRepository, llm: LLMProvider, explain_threshold: float = 0.8) -> None:
        self._repo = repo
        self._llm = llm
        self._threshold = explain_threshold

    def handle(self, ticket: Ticket) -> TriageResult:
        history = self._repo.get_billing_history(ticket.customer_id)
        if len(history) < 2:
            return self._escalate(ticket, "no billing history on file", {"delta": None})

        latest = history[-1]
        prior = history[-4:-1] if len(history) >= 4 else history[:-1]

        def avg(attr: str) -> float:
            return sum(getattr(r, attr) for r in prior) / len(prior)

        delta = latest.total_bill - avg("total_bill")
        if delta <= 0:
            return self._resolve(ticket, "Your bill did not increase this month.",
                                 {"delta": round(delta, 2), "explained_by": None})

        for item, friendly in _LINE_ITEMS.items():
            item_delta = getattr(latest, item) - avg(item)
            if item_delta >= self._threshold * delta:
                base = (f"Your bill rose by about €{delta:.0f} this month, and about "
                        f"€{item_delta:.0f} of that is {friendly}.")
                return self._resolve(ticket, self._phrase(base),
                                     {"delta": round(delta, 2), "explained_by": item,
                                      "amount": round(item_delta, 2)})

        return self._escalate(ticket, "unexplained billing anomaly",
                              {"delta": round(delta, 2), "explained_by": None})

    def _phrase(self, base: str) -> str:
        try:
            return self._llm.complete(_PHRASE_SYSTEM, base).text or base
        except Exception:  # phrasing must never change the decision
            logger.warning("billing phrasing LLM call failed; using template")
            return base

    def _resolve(self, ticket: Ticket, rationale: str, evidence: dict) -> TriageResult:
        return TriageResult(ticket_id=ticket.ticket_id, customer_id=ticket.customer_id,
                            category=Category.billing, status=Status.resolved,
                            rationale=rationale, evidence=evidence)

    def _escalate(self, ticket: Ticket, reason: str, evidence: dict) -> TriageResult:
        return TriageResult(ticket_id=ticket.ticket_id, customer_id=ticket.customer_id,
                            category=Category.billing, status=Status.escalated,
                            rationale=reason, evidence=evidence)
