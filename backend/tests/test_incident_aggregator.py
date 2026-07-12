import random

from app.streaming.incident import IncidentAggregator
from app.streaming.knowledge import StreamKnowledge
from app.streaming.models import IncidentStatus


def _agg() -> IncidentAggregator:
    return IncidentAggregator(StreamKnowledge())


def test_a_million_style_burst_collapses_to_one_incident():
    agg = _agg()
    phrasings = ["it keeps buffering", "stream is buffering again", "constant buffering",
                 "video keeps loading", "so much lag and stalling"]
    for i in range(10_000):
        agg.record(f"viewer-{i}", "match-final", random.choice(phrasings))
    incidents = agg.incidents()
    assert len(incidents) == 1                     # 10k reports -> ONE incident
    assert agg.total_reports == 10_000
    assert agg.total_triaged == 1                  # triaged ONCE, not 10k times
    assert incidents[0].affected_count == 10_000   # everyone is attached


def test_distinct_problems_make_distinct_incidents():
    agg = _agg()
    agg.record("v1", "match-final", "buffering constantly")
    agg.record("v2", "match-final", "audio is out of sync")
    agg.record("v3", "match-final", "black screen, nothing loads")
    assert len(agg.incidents()) == 3
    assert agg.total_triaged == 3


def test_same_tag_on_different_streams_are_separate_incidents():
    agg = _agg()
    agg.record("v1", "match-A", "buffering")
    agg.record("v2", "match-B", "buffering")
    assert len(agg.incidents()) == 2


def test_self_serve_issue_is_resolved():
    result = _agg().record("v1", "s", "the video keeps buffering")
    assert result.is_new
    assert result.incident.status is IncidentStatus.resolved
    assert result.incident.issue_tag == "buffering"


def test_outage_is_escalated():
    result = _agg().record("v1", "s", "black screen, stream is down")
    assert result.incident.status is IncidentStatus.escalated
    assert result.incident.issue_tag == "blackout"


def test_unknown_issue_escalates_as_other():
    result = _agg().record("v1", "s", "the mascot costume looks weird")
    assert result.incident.issue_tag == "other"
    assert result.incident.status is IncidentStatus.escalated


def test_ops_resolve_updates_incident():
    agg = _agg()
    inc = agg.record("v1", "s", "geo blocked in my region").incident
    assert inc.status is IncidentStatus.escalated
    updated = agg.resolve(inc.incident_id, "Rights cleared — the stream is now available.")
    assert updated is not None
    assert updated.status is IncidentStatus.resolved
    assert updated.resolved_at is not None


def test_new_report_after_resolve_reopens_instead_of_reusing_stale_message():
    agg = _agg()
    first = agg.record("v1", "s", "the mascot costume looks weird").incident
    agg.resolve(first.incident_id, "This has been resolved — thanks for your patience!")

    result = agg.record("v2", "s", "totally different unrelated confusion")

    assert result.is_new                                       # re-triaged, not attached to the dead incident
    assert result.incident.incident_id != first.incident_id
    assert result.incident.status is IncidentStatus.escalated  # fresh triage, not stuck "resolved"
    assert result.incident.affected_count == 1                 # doesn't inherit old count
    assert agg.total_triaged == 2
