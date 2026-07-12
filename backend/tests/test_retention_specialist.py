from app.agents.retention import RetentionSpecialist
from app.models import Status
from tests.conftest import FakeLLMProvider


def _spec(repo):
    return RetentionSpecialist(repo, FakeLLMProvider(text="Enjoy your Magenta Moments offer!"))


def test_loyal_customer_gets_offer(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C011"))
    assert r.status is Status.resolved
    assert r.evidence["qualified"] is True


def test_tenure_over_threshold_resolves(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C001")).status is Status.resolved


def test_high_plan_value_resolves(repo, ticket_factory):
    # C004: tenure 9 (below threshold) but plan_value 95 (>= 70) -> value path
    assert _spec(repo).handle(ticket_factory("C004")).status is Status.resolved


def test_new_low_value_customer_escalates(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C012"))
    assert r.status is Status.escalated
    assert r.rationale == "does not meet retention offer criteria"


def test_another_unqualified_escalates(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C006")).status is Status.escalated


def test_missing_profile_escalates(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C999")).status is Status.escalated
