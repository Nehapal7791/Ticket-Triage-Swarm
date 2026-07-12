import pytest
from pydantic import ValidationError

from app.models import Category, Status, TriageResult


def test_status_values():
    assert {s.value for s in Status} == {"resolved", "escalated"}


def test_triageresult_roundtrips_json():
    r = TriageResult(ticket_id="T1", customer_id="C1", category=Category.billing,
                     status=Status.resolved, rationale="ok", evidence={"delta": 5})
    assert TriageResult(**r.model_dump()) == r


def test_empty_description_is_rejected(ticket_factory):
    with pytest.raises(ValidationError):
        ticket_factory("C1", description="   ")
