"""Shared data models for filter pairs, candidates, and results."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

PAD_KEY = "__fw_pad"
DEFAULT_VECTOR = (1.0, 0.0)


class FilterFormatError(ValueError):
    """Raised when a native Chroma or Qdrant filter is structurally invalid."""


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True)
class FilterPair:
    """A paired source Chroma where-filter and destination Qdrant filter.

    ``expected`` is ``"different"`` for scenarios that should produce different
    eligibility, ``"equivalent"`` for controls, or ``None`` for exploratory
    adapter translations whose outcome is recorded rather than asserted.
    """

    id: str
    category: str  # incorrect | control | documented | adapter
    title: str
    source_filter: dict[str, Any] | None
    destination_filter: dict[str, Any] | None
    tags: tuple[str, ...] = ()
    expected: str | None = None
    provenance: str = ""
    highlights: tuple[dict[str, Any], ...] = ()
    adapter_input: dict[str, Any] | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "title": self.title,
            "tags": list(self.tags),
            "expected": self.expected,
            "provenance": self.provenance,
            "source_engine": "chroma",
            "source_filter": self.source_filter,
            "destination_engine": "qdrant",
            "destination_filter": self.destination_filter,
            "highlights": [dict(item) for item in self.highlights],
            "adapter_input": self.adapter_input,
        }


@dataclass(frozen=True)
class Candidate:
    index: int
    metadata: dict[str, Any]
    engine_metadata: dict[str, Any]
    cost: tuple[int, int, int, int, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "metadata": self.metadata,
            "cost": list(self.cost),
            "padded_for_chroma": PAD_KEY in self.engine_metadata,
        }
