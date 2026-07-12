from app.agents.billing import BillingSpecialist
from app.agents.network import NetworkSpecialist
from app.agents.retention import RetentionSpecialist
from app.agents.supervisor import Supervisor
from app.graph import build_triage_graph
from app.models import Category, Status
from app.orchestrator import Orchestrator
from tests.conftest import KeywordFakeLLM, ListAuditSink


def _build(repo):
    provider = KeywordFakeLLM()
    supervisor = Supervisor(provider)
    specialists = {
        Category.billing: BillingSpecialist(repo, provider),
        Category.network: NetworkSpecialist(repo),
        Category.retention: RetentionSpecialist(repo, provider),
    }
    return provider, supervisor, specialists


def test_graph_routes_billing_ticket(repo, ticket_factory):
    _, supervisor, specialists = _build(repo)
    graph = build_triage_graph(supervisor, specialists)
    state = graph.invoke({"ticket": ticket_factory("C001", "my bill is way too high")})
    assert state["category"] is Category.billing
    assert state["result"].category is Category.billing


def test_full_batch_counts(repo):
    provider, supervisor, specialists = _build(repo)
    orch = Orchestrator(supervisor, specialists, provider, ListAuditSink())
    report = orch.run_batch(repo.get_tickets())
    assert report.summary.total == 15
    assert report.summary.resolved == 10
    assert report.summary.escalated == 5


def test_summary_by_category(repo):
    provider, supervisor, specialists = _build(repo)
    orch = Orchestrator(supervisor, specialists, provider, ListAuditSink())
    bc = orch.run_batch(repo.get_tickets()).summary.by_category
    assert bc["billing"] == {"resolved": 3, "escalated": 2}
    assert bc["network"] == {"resolved": 4, "escalated": 1}
    assert bc["retention"] == {"resolved": 3, "escalated": 2}


def test_audit_record_per_ticket_with_evidence(repo):
    provider, supervisor, specialists = _build(repo)
    sink = ListAuditSink()
    Orchestrator(supervisor, specialists, provider, sink).run_batch(repo.get_tickets())
    assert len(sink.records) == 15
    billing_resolved = [r for r in sink.records
                        if r.category == "billing" and r.status == Status.resolved.value]
    assert billing_resolved and billing_resolved[0].decision["explained_by"]
