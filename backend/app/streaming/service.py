"""SupportService -- ties the aggregator to real-time delivery (and, once per
incident, the LLM for a friendly viewer-facing message).

Key property for scale: the LLM is called at most ONCE per distinct incident,
and that single message is broadcast to every affected viewer. One LLM call can
serve a million people.
"""
from __future__ import annotations

import logging

from starlette.concurrency import run_in_threadpool

from app.llm.provider import LLMProvider
from app.streaming.connections import ConnectionManager
from app.streaming.incident import IncidentAggregator
from app.streaming.models import Incident, Reply, Report

logger = logging.getLogger("streaming.service")

_PHRASE_SYSTEM = ("Rewrite this live-stream support message for a viewer in one short, "
                  "calm, friendly sentence. Keep any concrete instruction.")

# Only reached when the deterministic keyword match found no known issue type.
# The LLM here JUDGES the free text (still bounded to a fixed category set and
# validated below) -- it never invents facts, and it never gets to resolve an
# incident on its own; unmatched reports always stay escalated for a human.
_JUDGE_OTHER_SYSTEM = (
    "A live-stream viewer reported an issue that matched no known problem type. "
    "Read their message and reply with STRICT JSON only: "
    '{"category": "playback" | "access" | "billing" | "other", '
    '"message": "<one calm sentence acknowledging their specific issue and what happens next>"}. '
    "Never invent account details, dates, refund amounts, or promises you cannot verify. "
    'Use "other" if the issue is unclear or unrelated to the stream or account.'
)
_JUDGE_CATEGORIES = {"playback", "access", "billing", "other"}


def _parse_judgment(data: dict) -> tuple[str, str]:
    """Validate the LLM's judgment JSON. Raises on anything malformed so the
    caller falls back to the deterministic generic message -- never trust
    free-form model output past this boundary."""
    category = data.get("category")
    message = data.get("message")
    if category not in _JUDGE_CATEGORIES or not isinstance(message, str) or not message.strip():
        raise ValueError("malformed judgment")
    return category, message.strip()


class SupportService:
    def __init__(self, aggregator: IncidentAggregator, connections: ConnectionManager,
                 llm: LLMProvider | None = None) -> None:
        self._agg = aggregator
        self._conn = connections
        self._llm = llm

    async def handle_report(self, report: Report, phrase: bool = True,
                            announce: bool = True) -> Reply:
        result = self._agg.record(report.viewer_id, report.stream_id, report.text)
        incident = result.incident

        # Phrase (or, for an unmatched "other" incident, judge) a new incident
        # once (optional); reused for everyone attached to it.
        if result.is_new and phrase and self._llm is not None:
            if incident.issue_tag == "other":
                await run_in_threadpool(self._judge_other, incident, report.text)
            else:
                incident.message = await run_in_threadpool(self._phrase, incident.message)

        if announce:
            await self._conn.broadcast_ops({"type": "incident",
                                            "incident": incident.public(),
                                            "stats": self.snapshot()})
        return Reply(
            incident_id=incident.incident_id, stream_id=incident.stream_id,
            issue_tag=incident.issue_tag, category=incident.category,
            status=incident.status, message=incident.message,
            affected_count=incident.affected_count, new_incident=result.is_new,
        )

    async def resolve_incident(self, incident_id: str, message: str) -> Incident | None:
        incident = self._agg.resolve(incident_id, message)
        if incident is None:
            return None
        # Push the resolution to EVERY affected viewer at once, plus the ops board.
        await self._conn.broadcast_viewers(
            incident.viewer_ids, {"type": "resolution", "incident": incident.public()})
        await self._conn.broadcast_ops({"type": "incident",
                                        "incident": incident.public(),
                                        "stats": self.snapshot()})
        return incident

    async def announce_snapshot(self) -> None:
        await self._conn.broadcast_ops({"type": "snapshot",
                                        "incidents": [i.public() for i in self._agg.incidents()],
                                        "stats": self.snapshot()})

    @property
    def connections(self) -> ConnectionManager:
        return self._conn

    def incidents(self) -> list[Incident]:
        return self._agg.incidents()

    def snapshot(self) -> dict:
        reports = self._agg.total_reports
        triaged = self._agg.total_triaged
        return {
            "reports": reports,
            "triaged": triaged,
            "incidents": len(self._agg.incidents()),
            "viewers_online": self._conn.viewer_count(),
            "work_saved_pct": round(100 * (1 - triaged / reports), 2) if reports else 0.0,
        }

    def _phrase(self, base: str) -> str:
        try:
            return self._llm.complete(_PHRASE_SYSTEM, base).text or base  # type: ignore[union-attr]
        except Exception:
            logger.warning("stream phrasing LLM call failed; using template")
            return base

    def _judge_other(self, incident: Incident, text: str) -> None:
        """Runs once, only for a brand-new 'other' incident. On any failure or
        malformed output, the incident keeps its deterministic generic
        message/category untouched -- this never blocks or crashes triage."""
        try:
            category, message = _parse_judgment(
                self._llm.complete_json(_JUDGE_OTHER_SYSTEM, text))  # type: ignore[union-attr]
            incident.category = category
            incident.message = message
        except Exception:
            logger.warning("stream 'other' judgment LLM call failed; using generic fallback")
