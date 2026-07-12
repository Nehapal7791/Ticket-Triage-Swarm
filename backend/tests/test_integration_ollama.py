"""Integration tests that hit a REAL local LLM (Ollama) on the REAL CSV data.

These are opt-in and skipped by default, because they are slow and require Ollama
to be running -- unit tests stay fast, free, and offline. Enable with:

    RUN_OLLAMA_TESTS=1 pytest tests/test_integration_ollama.py -v

Optionally set LLM_MODEL (default: mistral:latest).

They prove two things at once:
  1. The pipeline works end-to-end against a genuine LLM (no API key -- local).
  2. The resolve/escalate DECISIONS are identical to the offline run, because the
     LLM only phrases text; the decisions are deterministic Python.
"""
from __future__ import annotations

import os
import socket

import pytest

from app.composition import build_orchestrator
from app.config import Settings
from app.data.repository import DataRepository
from tests.conftest import ListAuditSink


def _ollama_running() -> bool:
    try:
        socket.create_connection(("localhost", 11434), timeout=1).close()
        return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_OLLAMA_TESTS") != "1" or not _ollama_running(),
    reason="set RUN_OLLAMA_TESTS=1 and run Ollama locally to enable real-LLM tests",
)


def _settings() -> Settings:
    return Settings(llm_provider="ollama", llm_model=os.getenv("LLM_MODEL", "mistral:latest"))


def test_real_llm_classifies_on_real_data():
    from app.agents.supervisor import Supervisor
    from app.llm.factory import get_llm_provider

    sup = Supervisor(get_llm_provider(_settings()))
    repo = DataRepository()
    for ticket in repo.get_tickets()[:3]:  # a few, to keep it quick
        result = sup.classify(ticket.description)
        assert result.method == "llm"  # the real model answered (not the fallback)
        assert result.category.value in {"billing", "network", "retention"}


def test_real_llm_batch_decisions_are_deterministic():
    repo = DataRepository()
    orchestrator, _ = build_orchestrator(_settings(), repo=repo, audit_sink=ListAuditSink())
    report = orchestrator.run_batch(repo.get_tickets())
    # Same decisions as the offline run -- the LLM only changed the wording.
    assert report.summary.total == 15
    assert report.summary.resolved == 10
    assert report.summary.escalated == 5
