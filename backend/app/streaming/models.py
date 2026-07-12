"""Domain models for the real-time streaming-support system."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel


class IncidentStatus(str, Enum):
    resolved = "resolved"    # a self-serve fix we can broadcast to viewers
    escalated = "escalated"  # needs ops / engineers (e.g. a real outage)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Report(BaseModel):
    """One viewer reporting one problem while watching a stream."""
    viewer_id: str
    stream_id: str
    text: str


class Reply(BaseModel):
    """What the bot sends back to the reporting viewer."""
    incident_id: str
    stream_id: str
    issue_tag: str
    category: str
    status: IncidentStatus
    message: str
    affected_count: int
    new_incident: bool


@dataclass
class Incident:
    """One distinct problem on one stream. Many viewer reports attach to it."""
    incident_id: str
    stream_id: str
    issue_tag: str
    category: str
    status: IncidentStatus
    message: str
    affected_count: int = 0
    first_seen: str = field(default_factory=_now)
    resolved_at: str | None = None
    viewer_ids: set[str] = field(default_factory=set)

    def public(self) -> dict:
        """JSON-safe view (drops the viewer_ids set) for WS/API."""
        return {
            "incident_id": self.incident_id,
            "stream_id": self.stream_id,
            "issue_tag": self.issue_tag,
            "category": self.category,
            "status": self.status.value,
            "message": self.message,
            "affected_count": self.affected_count,
            "first_seen": self.first_seen,
            "resolved_at": self.resolved_at,
        }
