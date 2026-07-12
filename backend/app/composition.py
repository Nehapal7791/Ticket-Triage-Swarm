"""Composition root: the one place the whole object graph is wired together."""
from __future__ import annotations

from pathlib import Path

from app.agents.billing import BillingSpecialist
from app.agents.network import NetworkSpecialist
from app.agents.retention import RetentionSpecialist
from app.agents.base import Specialist
from app.agents.supervisor import Supervisor
from app.audit import AuditSink, JsonlAuditSink
from app.config import Settings
from app.data.repository import DataRepository
from app.llm.factory import get_llm_provider
from app.models import Category
from app.orchestrator import Orchestrator


def build_orchestrator(settings: Settings, repo: DataRepository | None = None,
                       audit_sink: AuditSink | None = None) -> tuple[Orchestrator, DataRepository]:
    repo = repo or DataRepository()
    provider = get_llm_provider(settings)
    supervisor = Supervisor(provider)
    specialists: dict[Category, Specialist] = {
        Category.billing: BillingSpecialist(repo, provider, settings.billing_explain_threshold),
        Category.network: NetworkSpecialist(repo),
        Category.retention: RetentionSpecialist(repo, provider,
                                                settings.retention_tenure_months,
                                                settings.retention_plan_value),
    }
    sink = audit_sink or JsonlAuditSink(Path(settings.output_dir) / "audit.jsonl")
    return Orchestrator(supervisor, specialists, provider, sink), repo
