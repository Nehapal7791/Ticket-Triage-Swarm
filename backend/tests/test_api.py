import pytest
from fastapi.testclient import TestClient

from app.agents.billing import BillingSpecialist
from app.agents.network import NetworkSpecialist
from app.agents.retention import RetentionSpecialist
from app.agents.supervisor import Supervisor
from app.data.repository import DataRepository
from app.errors import DataNotFoundError, ProviderUnavailableError
from app.llm.provider import LLMStats
from app.main import app
from app.models import Category
from app.orchestrator import Orchestrator
from tests.conftest import KeywordFakeLLM, ListAuditSink


def _fake_orchestrator():
    repo = DataRepository()
    provider = KeywordFakeLLM()
    specialists = {
        Category.billing: BillingSpecialist(repo, provider),
        Category.network: NetworkSpecialist(repo),
        Category.retention: RetentionSpecialist(repo, provider),
    }
    return Orchestrator(Supervisor(provider), specialists, provider, ListAuditSink())


@pytest.fixture
def client():
    with TestClient(app) as c:  # runs lifespan; override with an offline orchestrator
        c.app.state.orchestrator = _fake_orchestrator()
        yield c


def test_health_ok(client):
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"


def test_run_returns_15_results(client):
    body = client.post("/api/v1/triage/run").json()
    assert len(body["results"]) == 15
    assert body["summary"]["resolved"] == 10
    assert body["summary"]["escalated"] == 5


def test_response_has_request_id_header(client):
    assert client.get("/api/v1/health").headers.get("X-Request-ID")


class _RaisingOrchestrator:
    def run_batch(self, tickets, output_path=None):
        raise DataNotFoundError("sample data missing")


def test_domain_error_maps_to_envelope(client):
    client.app.state.orchestrator = _RaisingOrchestrator()
    resp = client.post("/api/v1/triage/run")
    assert resp.status_code == 404
    err = resp.json()["error"]
    assert err["code"] == "DATA_NOT_FOUND"
    assert err["status"] == 404
    assert err["request_id"]


def test_domain_error_header_matches_body_request_id(client):
    client.app.state.orchestrator = _RaisingOrchestrator()
    resp = client.post("/api/v1/triage/run")
    assert resp.headers["X-Request-ID"] == resp.json()["error"]["request_id"]


class _RaisingProvider:
    name = "raise"
    model = "raise"

    def __init__(self):
        self.stats = LLMStats()

    def complete(self, system, user):
        raise ProviderUnavailableError("down")

    def complete_json(self, system, user):
        raise ProviderUnavailableError("down")

    def snapshot(self):
        return LLMStats()


def test_provider_unavailable_maps_to_503(client):
    # A required supervisor LLM call failing must propagate through the graph to a 503.
    repo = DataRepository()
    provider = _RaisingProvider()
    specialists = {
        Category.billing: BillingSpecialist(repo, provider),
        Category.network: NetworkSpecialist(repo),
        Category.retention: RetentionSpecialist(repo, provider),
    }
    client.app.state.orchestrator = Orchestrator(
        Supervisor(provider), specialists, provider, ListAuditSink())
    resp = client.post("/api/v1/triage/run")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "PROVIDER_UNAVAILABLE"


def test_unexpected_error_is_generic_500_with_request_id():
    class _Boom:
        def run_batch(self, tickets, output_path=None):
            raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as c:
        c.app.state.orchestrator = _Boom()
        resp = c.post("/api/v1/triage/run")
        assert resp.status_code == 500
        err = resp.json()["error"]
        assert err["code"] == "INTERNAL_ERROR"
        assert "secret internal detail" not in resp.text  # no leak
        # Bug fix regression guard: the id must survive to the outer 500 handler.
        assert err["request_id"] != "-"
        assert resp.headers["X-Request-ID"] == err["request_id"]
