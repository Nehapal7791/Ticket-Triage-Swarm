"""Streaming issue knowledge base (loaded from stream_fixes.csv).

Provides a fast, deterministic `match_tag` used as the incident *signature* — no
LLM needed on the hot path, which is what lets us cluster millions of reports.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

_DATA = Path(__file__).parent.parent / "data" / "stream_fixes.csv"


@dataclass(frozen=True)
class StreamFix:
    issue_tag: str
    keywords: tuple[str, ...]
    category: str
    self_serve: bool
    fix_step: str


class StreamKnowledge:
    def __init__(self, path: Path | None = None) -> None:
        self._fixes: dict[str, StreamFix] = {}
        with (path or _DATA).open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self._fixes[r["issue_tag"]] = StreamFix(
                    issue_tag=r["issue_tag"],
                    keywords=tuple(k.strip().lower() for k in r["keywords"].split("|")),
                    category=r["category"],
                    self_serve=r["self_serve"].strip().lower() == "true",
                    fix_step=r["fix_step"],
                )
        # (keyword, tag) pairs, longest keyword first so specific phrases win.
        self._keywords = sorted(
            ((kw, fx.issue_tag) for fx in self._fixes.values() for kw in fx.keywords),
            key=lambda pair: len(pair[0]), reverse=True,
        )

    def match_tag(self, text: str) -> str:
        """Deterministic signature for a report. Returns 'other' if unknown."""
        lowered = text.lower()
        for keyword, tag in self._keywords:
            if keyword in lowered:
                return tag
        return "other"

    def get(self, tag: str) -> StreamFix | None:
        return self._fixes.get(tag)

    def tags(self) -> list[str]:
        return list(self._fixes)
