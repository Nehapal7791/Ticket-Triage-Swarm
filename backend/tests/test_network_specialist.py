from app.agents.network import NetworkSpecialist
from app.models import Status


def _spec(repo):
    return NetworkSpecialist(repo)


def test_dropping_matches(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C006", "my wifi keeps dropping"))
    assert r.status is Status.resolved
    assert r.evidence["matched_keyword"]


def test_slow_matches(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C007", "internet is slow at night")).status is Status.resolved


def test_no_signal_matches_full_phrase(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C008", "i have no signal at all"))
    assert r.status is Status.resolved
    assert r.evidence["matched_keyword"] == "no signal"


def test_router_matches(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C009", "my router keeps restarting")).status is Status.resolved


def test_unknown_issue_escalates(repo, ticket_factory):
    r = _spec(repo).handle(ticket_factory("C010", "nothing loads and the lights look strange"))
    assert r.status is Status.escalated
    assert r.rationale == "no matching known fix"


def test_matching_is_case_insensitive(repo, ticket_factory):
    assert _spec(repo).handle(ticket_factory("C006", "MY WIFI IS DROPPING")).status is Status.resolved
