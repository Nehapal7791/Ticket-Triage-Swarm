"""The Incident Aggregator -- the core of fast-at-scale support.

Reports are clustered by signature (stream_id, issue_tag). The FIRST report of a
signature is triaged once and opens an incident; every later matching report just
attaches (affected_count++). So N reports cause only M triage runs, where M is the
number of *distinct* problems -- a million "buffering" reports become one incident.

This class is pure and deterministic (no LLM, no I/O), so it is trivially
testable and extremely fast on the hot path.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from app.streaming.knowledge import StreamKnowledge
from app.streaming.models import Incident, IncidentStatus


@dataclass
class AggregationResult:
    incident: Incident
    is_new: bool


class IncidentAggregator:
    def __init__(self, knowledge: StreamKnowledge) -> None:
        self._kb = knowledge
        self._by_key: dict[tuple[str, str], Incident] = {}
        self._by_id: dict[str, Incident] = {}
        self.total_reports = 0   # every report received
        self.total_triaged = 0   # distinct problems actually triaged

    def record(self, viewer_id: str, stream_id: str, text: str) -> AggregationResult:
        self.total_reports += 1
        tag = self._kb.match_tag(text)          # fast, deterministic signature
        key = (stream_id, tag)

        incident = self._by_key.get(key)
        # `resolved_at` is only set by ops via `resolve()` -- a self-serve fix
        # is *created* with status=resolved and must still collapse normally.
        if incident is not None and incident.resolved_at is None:
            # hot path: still open (or a standing self-serve fix) -> just attach
            incident.affected_count += 1
            incident.viewer_ids.add(viewer_id)
            return AggregationResult(incident, is_new=False)

        # First report of this problem, or ops already closed out the prior
        # incident for this tag -> re-triage from the KB instead of reusing a
        # dead "resolved" message for what may be a brand-new occurrence.
        self.total_triaged += 1
        fix = self._kb.get(tag)
        if fix and fix.self_serve:
            status, message, category = IncidentStatus.resolved, fix.fix_step, fix.category
        elif fix:
            status, message, category = IncidentStatus.escalated, fix.fix_step, fix.category
        else:
            status, message, category = (
                IncidentStatus.escalated,
                "We've flagged this to our support team and are looking into it.",
                "other",
            )

        incident = Incident(
            incident_id=str(uuid.uuid4()), stream_id=stream_id, issue_tag=tag,
            category=category, status=status, message=message,
            affected_count=1, viewer_ids={viewer_id},
        )
        self._by_key[key] = incident
        self._by_id[incident.incident_id] = incident
        return AggregationResult(incident, is_new=True)

    def resolve(self, incident_id: str, message: str) -> Incident | None:
        """Ops resolves an escalated incident; caller broadcasts to attached viewers."""
        incident = self._by_id.get(incident_id)
        if incident is None:
            return None
        incident.status = IncidentStatus.resolved
        incident.message = message
        incident.resolved_at = datetime.now(timezone.utc).isoformat()
        return incident

    def get(self, incident_id: str) -> Incident | None:
        return self._by_id.get(incident_id)

    def incidents(self) -> list[Incident]:
        return list(self._by_id.values())
