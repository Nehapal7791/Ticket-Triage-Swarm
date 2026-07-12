import pytest

from app.config import Settings
from app.errors import ProviderConfigError
from app.llm.factory import get_llm_provider
from app.llm.openai_compatible import _extract_json


def test_default_provider_is_ollama():
    assert Settings.model_fields["llm_provider"].default == "ollama"


def test_factory_builds_ollama():
    # Ollama needs no real key, so this constructs without network.
    assert get_llm_provider(Settings(llm_provider="ollama")).name == "ollama"


def test_factory_builds_grok_with_key():
    provider = get_llm_provider(Settings(llm_provider="grok", xai_api_key="test-key"))
    assert provider.name == "grok"


def test_factory_grok_without_key_raises():
    with pytest.raises(ProviderConfigError):
        get_llm_provider(Settings(llm_provider="grok", xai_api_key=""))


def test_factory_builds_groq_with_key():
    provider = get_llm_provider(Settings(llm_provider="groq", groq_api_key="test-key"))
    assert provider.name == "groq"


def test_factory_groq_without_key_raises():
    with pytest.raises(ProviderConfigError):
        get_llm_provider(Settings(llm_provider="groq", groq_api_key=""))


def test_unknown_provider_raises():
    with pytest.raises(ProviderConfigError):
        get_llm_provider(Settings(llm_provider="banana"))


def test_json_extractor_handles_wrapped_text():
    assert _extract_json('Sure! {"category":"network"} ok') == {"category": "network"}
