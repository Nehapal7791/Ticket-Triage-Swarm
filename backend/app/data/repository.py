"""Data access layer. Hides "it's a CSV" behind typed getters (Repository pattern).

Swap this class for a DB-backed one later and no agent changes.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from app.errors import DataNotFoundError
from app.models import Ticket

_DATA_DIR = Path(__file__).parent  # CSVs live next to this file


@dataclass(frozen=True)
class BillingRow:
    customer_id: str
    month: str
    data_used_gb: float
    minutes_used: int
    roaming_charge: float
    plan_cost: float
    total_bill: float


@dataclass(frozen=True)
class NetworkFix:
    issue_keyword: str
    fix_step: str


@dataclass(frozen=True)
class CustomerProfile:
    customer_id: str
    tenure_months: int
    plan_value: int
    loyalty_points: int


def _read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise DataNotFoundError(f"Required data file is missing: {path.name}")
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class DataRepository:
    """Loads the four CSV files once and exposes typed lookups."""

    def __init__(self, data_dir: Path | None = None) -> None:
        d = data_dir or _DATA_DIR
        self._tickets = [
            Ticket(ticket_id=r["ticket_id"], customer_id=r["customer_id"], description=r["description"])
            for r in _read_rows(d / "tickets.csv")
        ]
        self._billing: dict[str, list[BillingRow]] = {}
        for r in _read_rows(d / "billing_records.csv"):
            row = BillingRow(
                customer_id=r["customer_id"],
                month=r["month"],
                data_used_gb=float(r["data_used_gb"]),
                minutes_used=int(r["minutes_used"]),
                roaming_charge=float(r["roaming_charge"]),
                plan_cost=float(r["plan_cost"]),
                total_bill=float(r["total_bill"]),
            )
            self._billing.setdefault(row.customer_id, []).append(row)
        for rows in self._billing.values():
            rows.sort(key=lambda x: x.month)

        self._fixes = [
            NetworkFix(issue_keyword=r["issue_keyword"], fix_step=r["fix_step"])
            for r in _read_rows(d / "network_fixes.csv")
        ]
        self._profiles = {
            r["customer_id"]: CustomerProfile(
                customer_id=r["customer_id"],
                tenure_months=int(r["tenure_months"]),
                plan_value=int(r["plan_value"]),
                loyalty_points=int(r["loyalty_points"]),
            )
            for r in _read_rows(d / "customer_profiles.csv")
        }

    def get_tickets(self) -> list[Ticket]:
        return list(self._tickets)

    def get_billing_history(self, customer_id: str) -> list[BillingRow]:
        return list(self._billing.get(customer_id, []))

    def get_network_fixes(self) -> list[NetworkFix]:
        return list(self._fixes)

    def get_customer_profile(self, customer_id: str) -> CustomerProfile | None:
        return self._profiles.get(customer_id)
