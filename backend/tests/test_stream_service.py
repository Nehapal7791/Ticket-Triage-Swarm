import asyncio

import pytest

from app.streaming.connections import ConnectionManager
from app.streaming.incident import IncidentAggregator
from app.streaming.knowledge import StreamKnowledge
from app.streaming.models import Report
from app.streaming.service import SupportService, _parse_judgment
from tests.conftest import FakeLLMProvider


def _service(llm=None) -> SupportService:
    return SupportService(IncidentAggregator(StreamKnowledge()), ConnectionManager(), llm)


def _run(coro):
    return asyncio.run(coro)


def test_parse_judgment_accepts_valid_json():
    category, message = _parse_judgment({"category": "billing", "message": "We'll check your charge."})
    assert category == "billing"
    assert message == "We'll check your charge."


@pytest.mark.parametrize("bad", [
    {},
    {"category": "not-a-real-category", "message": "hi"},
    {"category": "billing", "message": ""},
    {"category": "billing", "message": 123},
    {"category": "billing"},
])
def test_parse_judgment_rejects_malformed_json(bad):
    with pytest.raises(ValueError):
        _parse_judgment(bad)


def test_unmatched_report_gets_llm_judged_category_and_message():
    llm = FakeLLMProvider(json_value={
        "category": "billing",
        "message": "Sounds like a charge issue — we're checking your account now.",
    })
    service = _service(llm)

    reply = _run(service.handle_report(
        Report(viewer_id="v1", stream_id="s", text="there's a weird overlay logo on my screen, not sure what it means"),
        announce=False,
    ))

    assert reply.category == "billing"
    assert reply.message == "Sounds like a charge issue — we're checking your account now."
    assert reply.status == "escalated"          # judgment never auto-resolves
    assert llm.stats.calls == 1                 # one judged call, not the phrasing path


def test_unmatched_report_falls_back_when_llm_output_is_malformed():
    llm = FakeLLMProvider(json_value={"category": "not-real", "message": "x"})
    service = _service(llm)

    reply = _run(service.handle_report(
        Report(viewer_id="v1", stream_id="s", text="the mascot costume looks weird"),
        announce=False,
    ))

    assert reply.category == "other"             # untouched deterministic fallback
    assert reply.message == "We've flagged this to our support team and are looking into it."


def test_unmatched_report_falls_back_when_llm_raises():
    llm = FakeLLMProvider(raises=True)
    service = _service(llm)

    reply = _run(service.handle_report(
        Report(viewer_id="v1", stream_id="s", text="the mascot costume looks weird"),
        announce=False,
    ))

    assert reply.category == "other"
    assert reply.message == "We've flagged this to our support team and are looking into it."


def test_known_issue_still_uses_phrasing_not_judgment():
    llm = FakeLLMProvider(text="Try lowering quality to Auto.")
    service = _service(llm)

    reply = _run(service.handle_report(
        Report(viewer_id="v1", stream_id="s", text="the stream keeps buffering"),
        announce=False,
    ))

    assert reply.issue_tag == "buffering"
    assert reply.message == "Try lowering quality to Auto."
    assert llm.stats.calls == 1                  # went through complete(), not complete_json()


def test_second_report_on_same_other_bucket_reuses_judged_result_no_new_llm_call():
    llm = FakeLLMProvider(json_value={"category": "access", "message": "Checking your login."})
    service = _service(llm)

    _run(service.handle_report(
        Report(viewer_id="v1", stream_id="s", text="weird glitch one"), announce=False))
    reply2 = _run(service.handle_report(
        Report(viewer_id="v2", stream_id="s", text="weird glitch two"), announce=False))

    assert reply2.new_incident is False
    assert reply2.category == "access"
    assert llm.stats.calls == 1                  # judged once, reused for the second report
