"""Factory: one place decides which provider to build from configuration."""
from __future__ import annotations

from app.config import Settings
from app.errors import ProviderConfigError
from app.llm.openai_compatible import OpenAICompatibleProvider
from app.llm.provider import LLMProvider

# provider -> (default base_url, settings attr holding the key)
_PROVIDERS = {
    "grok": ("https://api.x.ai/v1", "xai_api_key"),
    "groq": ("https://api.groq.com/openai/v1", "groq_api_key"),
    "openai": ("https://api.openai.com/v1", "openai_api_key"),
    "ollama": ("http://localhost:11434/v1", "ollama_api_key"),
}


def get_llm_provider(settings: Settings) -> LLMProvider:
    provider = settings.llm_provider.lower()

    if provider not in _PROVIDERS:
        raise ProviderConfigError(
            f"Unknown LLM_PROVIDER {provider!r}. Use one of: {', '.join(_PROVIDERS)}."
        )

    default_base, key_attr = _PROVIDERS[provider]
    api_key = getattr(settings, key_attr, "")
    if not api_key:
        raise ProviderConfigError(
            f"LLM_PROVIDER={provider} but no API key is set ({key_attr.upper()})."
        )
    base_url = settings.llm_base_url or default_base
    return OpenAICompatibleProvider(
        name=provider,
        base_url=base_url,
        api_key=api_key,
        model=settings.llm_model,
        timeout=settings.llm_timeout_seconds,
    )
