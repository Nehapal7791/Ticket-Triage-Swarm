"""Run the whole batch from the terminal (no server). Great for the demo.

    python -m scripts.run_batch_cli
"""
from __future__ import annotations

import uuid
from pathlib import Path

from app.composition import build_orchestrator
from app.config import get_settings
from app.observability import configure_logging, request_id_var


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, "console")
    request_id_var.set(str(uuid.uuid4()))

    orchestrator, repo = build_orchestrator(settings)
    tickets = repo.get_tickets()
    output = Path(settings.output_dir) / "triage_report.json"
    report = orchestrator.run_batch(tickets, output_path=output)

    print(f"\n  Ticket Triage Swarm  (provider={settings.llm_provider})\n")
    print(f"  {'ID':<6}{'CUSTOMER':<10}{'CATEGORY':<11}{'STATUS':<11}RATIONALE")
    print("  " + "-" * 90)
    for r in report.results:
        rationale = (r.rationale[:52] + "...") if len(r.rationale) > 55 else r.rationale
        print(f"  {r.ticket_id:<6}{r.customer_id:<10}{r.category.value:<11}{r.status.value:<11}{rationale}")

    s = report.summary
    print("  " + "-" * 90)
    print(f"\n  Total: {s.total}   Resolved: {s.resolved}   Escalated: {s.escalated}")
    for cat, counts in s.by_category.items():
        print(f"    {cat:<11} resolved={counts['resolved']}  escalated={counts['escalated']}")
    print(f"\n  Report -> {output}")
    print(f"  Audit  -> {Path(settings.output_dir) / 'audit.jsonl'}\n")


if __name__ == "__main__":
    main()
