from app.agents.supervisor import Supervisor
from app.models import Category
from tests.conftest import FakeLLMProvider


def test_classifies_billing():
    s = Supervisor(FakeLLMProvider(json_value={"category": "billing"}))
    assert s.classify("my bill is high").category is Category.billing


def test_classifies_network():
    s = Supervisor(FakeLLMProvider(json_value={"category": "network"}))
    assert s.classify("wifi down").category is Category.network


def test_classifies_retention():
    s = Supervisor(FakeLLMProvider(json_value={"category": "retention"}))
    assert s.classify("i want to cancel").category is Category.retention


def test_invalid_category_falls_back_to_keyword():
    s = Supervisor(FakeLLMProvider(json_value={"category": "banana"}))
    result = s.classify("my wifi keeps dropping")
    assert result.category is Category.network
    assert result.method == "keyword_fallback"


def test_empty_llm_response_falls_back():
    s = Supervisor(FakeLLMProvider(json_value={}))
    result = s.classify("i want to cancel my plan and switch")
    assert result.category is Category.retention
    assert result.method == "keyword_fallback"
