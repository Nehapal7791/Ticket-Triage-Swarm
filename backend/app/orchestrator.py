"""Orchestrator -- the one entry point that routes and reports (Facade).

Routing itself runs through a LangGraph supervisor graph (see graph.py). The
orchestrator wraps each graph run with the cross-cutting concerns the graph
should not own: usage measurement, the audit trail, and the batch summary.
"""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.agents.base import Specialist
from app.agents.supervisor import Supervisor
from app.audit import AuditRecord, AuditSink
from app.graph import build_triage_graph
from app.llm.provider import LLMProvider
from app.models import BatchReport, Category, Status, Summary, Ticket, TriageResult
from app.observability import request_id_var

logger = logging.getLogger("orchestrator")


class Orchestrator:
    def __init__(self, supervisor: Supervisor, specialists: dict[Category, Specialist],
                 provider: LLMProvider, audit_sink: AuditSink) -> None:
        self._specialists = specialists
        self._provider = provider
        self._audit = audit_sink
        self._graph = build_triage_graph(supervisor, specialists)

    def route(self, ticket: Ticket) -> TriageResult:
        # The before/after delta on the provider's cumulative counters is correct
        # only because run_batch processes tickets sequentially. If the batch is
        # ever parallelized, per-ticket LLM usage must be measured another way.
        started = time.perf_counter()
        before = self._provider.snapshot()

        state = self._graph.invoke({"ticket": ticket})
        result: TriageResult = state["result"]
        classified_by: str = state["classified_by"]

        after = self._provider.snapshot()
        total_latency_ms = int((time.perf_counter() - started) * 1000)

        self._audit.write(AuditRecord(
            audit_id=str(uuid.uuid4()),
            ts=datetime.now(timezone.utc).isoformat(),
            request_id=request_id_var.get(),
            ticket_id=ticket.ticket_id,
            customer_id=ticket.customer_id,
            category=result.category.value,
            classified_by=classified_by,
            specialist=type(self._specialists[result.category]).__name__,
            status=result.status.value,
            decision=result.evidence,
            rationale=result.rationale,
            llm={"provider": self._provider.name, "model": self._provider.model,
                 "calls": after.calls - before.calls,
                 "tokens": after.tokens - before.tokens,
                 "latency_ms": after.latency_ms - before.latency_ms},
            total_latency_ms=total_latency_ms,
        ))
        logger.info("ticket_routed id=%s category=%s status=%s",
                    ticket.ticket_id, result.category.value, result.status.value)
        return result

    def run_batch(self, tickets: list[Ticket], output_path: Path | None = None) -> BatchReport:
        results = [self.route(t) for t in tickets]
        report = BatchReport(results=results, summary=self._summarize(results))
        if output_path is not None:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return report

    @staticmethod
    def _summarize(results: list[TriageResult]) -> Summary:
        by_category: dict[str, dict[str, int]] = {
            c.value: {"resolved": 0, "escalated": 0} for c in Category
        }
        resolved = escalated = 0
        for r in results:
            key = "resolved" if r.status is Status.resolved else "escalated"
            by_category[r.category.value][key] += 1
            if r.status is Status.resolved:
                resolved += 1
            else:
                escalated += 1
        return Summary(total=len(results), resolved=resolved,
                       escalated=escalated, by_category=by_category)
