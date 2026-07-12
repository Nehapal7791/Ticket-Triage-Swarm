"""Retention specialist.

The DECISION is a plain rule on tenure / plan value. The LLM is used ONLY to
draft the Magenta Moments loyalty offer from the customer's real numbers.
"""
from __future__ import annotations

import logging

from app.data.repository import DataRepository
from app.llm.provider import LLMProvider
from app.models import Category, Status, Ticket, TriageResult

logger = logging.getLogger("agents.retention")

_OFFER_SYSTEM = ("Write a short, warm 'Magenta Moments' retention offer (1-2 sentences) "
                 "that invites the customer to redeem their loyalty points. Keep the number.")


class RetentionSpecialist:
    category = Category.retention

    def __init__(self, repo: DataRepository, llm: LLMProvider,
                 tenure_threshold: int = 12, plan_value_threshold: int = 70) -> None:
        self._repo = repo
        self._llm = llm
        self._tenure = tenure_threshold
        self._plan_value = plan_value_threshold

    def handle(self, ticket: Ticket) -> TriageResult:
        profile = self._repo.get_customer_profile(ticket.customer_id)
        if profile is None:
            return self._escalate(ticket, "no customer profile on file", {"qualified": False})

        qualifies = profile.tenure_months > self._tenure or profile.plan_value >= self._plan_value
        evidence: dict[str, object] = {"tenure_months": profile.tenure_months,
                                       "plan_value": profile.plan_value, "qualified": qualifies}
        if not qualifies:
            return self._escalate(ticket, "does not meet retention offer criteria", evidence)

        base = (f"As a valued customer with {profile.loyalty_points} Magenta Moments points, "
                f"you can redeem them for a reward or bill credit to thank you for staying with us.")
        return TriageResult(
            ticket_id=ticket.ticket_id, customer_id=ticket.customer_id,
            category=Category.retention, status=Status.resolved,
            rationale=self._phrase(base), evidence=evidence,
        )

    def _phrase(self, base: str) -> str:
        try:
            return self._llm.complete(_OFFER_SYSTEM, base).text or base
        except Exception:
            logger.warning("retention phrasing LLM call failed; using template")
            return base

    def _escalate(self, ticket: Ticket, reason: str, evidence: dict) -> TriageResult:
        return TriageResult(ticket_id=ticket.ticket_id, customer_id=ticket.customer_id,
                            category=Category.retention, status=Status.escalated,
                            rationale=reason, evidence=evidence)
