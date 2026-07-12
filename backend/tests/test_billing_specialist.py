from app.agents.billing import BillingSpecialist
from app.models import Status
from tests.conftest import FakeLLMProvider


def _spec(repo, **kw):
    return BillingSpecialist(repo, FakeLLMProvider(text="Your roaming charge explains it."), **kw)


def test_roaming_spike_is_resolved(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C001"))
    assert r.status is Status.resolved
    assert r.evidence["explained_by"] == "roaming_charge"


def test_plan_change_is_resolved(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C004"))
    assert r.status is Status.resolved
    assert r.evidence["explained_by"] == "plan_cost"


def test_unexplained_spike_escalates(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C003"))
    assert r.status is Status.escalated
    assert r.rationale == "unexplained billing anomaly"


def test_another_unexplained_escalates(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C005")).status is Status.escalated


def test_no_history_escalates(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C999")).status is Status.escalated


def test_llm_failure_still_resolves_with_template(repo, ticket_factory):
    spec = BillingSpecialist(repo, FakeLLMProvider(raises=True))
    r = spec.handle(ticket_factory("C001"))
    assert r.status is Status.resolved  # decision unaffected by LLM failure
    assert r.rationale  # non-empty template fallback
