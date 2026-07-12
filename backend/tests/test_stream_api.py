import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.streaming.connections import ConnectionManager
from app.streaming.incident import IncidentAggregator
from app.streaming.knowledge import StreamKnowledge
from app.streaming.service import SupportService


@pytest.fixture
def client():
    with TestClient(app) as c:
        # Override with an LLM-free support service so tests never hit a model.
        c.app.state.support = SupportService(
            IncidentAggregator(StreamKnowledge()), ConnectionManager(), llm=None)
        yield c


def test_report_returns_resolution_for_known_issue(client):
    body = client.post("/api/v1/stream/report", json={
        "viewer_id": "v1", "stream_id": "s", "text": "the stream keeps buffering"}).json()
    assert body["status"] == "resolved"
    assert body["issue_tag"] == "buffering"
    assert body["new_incident"] is True


def test_second_same_report_attaches_not_new(client):
    client.post("/api/v1/stream/report", json={
        "viewer_id": "v1", "stream_id": "s", "text": "buffering"})
    body = client.post("/api/v1/stream/report", json={
        "viewer_id": "v2", "stream_id": "s", "text": "still buffering"}).json()
    assert body["new_incident"] is False
    assert body["affected_count"] == 2


def test_simulate_collapses_burst(client):
    body = client.post("/api/v1/stream/simulate",
                       json={"stream_id": "match-final", "count": 3000}).json()
    assert body["stats"]["reports"] == 3000
    assert body["stats"]["triaged"] <= 5          # a handful of distinct problems
    assert body["stats"]["work_saved_pct"] > 99   # the collapse
    total_affected = sum(i["affected_count"] for i in body["incidents"])
    assert total_affected == 3000                 # everyone accounted for


def test_ops_can_resolve_an_incident(client):
    rep = client.post("/api/v1/stream/report", json={
        "viewer_id": "v1", "stream_id": "s", "text": "black screen, nothing loads"}).json()
    assert rep["status"] == "escalated"
    resolved = client.post(f"/api/v1/stream/incidents/{rep['incident_id']}/resolve",
                           json={"message": "Feed restored."}).json()
    assert resolved["status"] == "resolved"
    assert resolved["resolved_at"]
