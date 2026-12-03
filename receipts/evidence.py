"""Evidence records: the only way a fact may enter a report."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

MAX_EXCERPT = 1200


@dataclass(frozen=True)
class Evidence:
    key: str
    value: Any  # number, str, bool, None, or list
    unit: str  # "usd", "pct", "days", "tokens", "" ...
    source: str  # "coingecko" | "solana-rpc"
    endpoint: str  # URL path or JSON-RPC method
    params: dict = field(default_factory=dict)
    fetched_at: str = ""  # ISO-8601 UTC
    raw_excerpt: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def excerpt(obj: Any) -> str:
    """Compact JSON excerpt of the raw response fragment a value came from."""
    s = json.dumps(obj, default=str, separators=(",", ":"))
    return s if len(s) <= MAX_EXCERPT else s[: MAX_EXCERPT - 3] + "..."


class EvidenceStore:
    def __init__(self) -> None:
        self._items: dict[str, Evidence] = {}

    def add(self, ev: Evidence) -> None:
        self._items[ev.key] = ev

    def get(self, key: str) -> Evidence | None:
        return self._items.get(key)

    def value(self, key: str, default: Any = None) -> Any:
        ev = self._items.get(key)
        return default if ev is None else ev.value

    def has(self, key: str) -> bool:
        return key in self._items

    def all(self) -> list[Evidence]:
        return list(self._items.values())

    def numbers(self) -> list[float]:
        return [
            float(e.value)
            for e in self._items.values()
            if isinstance(e.value, (int, float)) and not isinstance(e.value, bool)
        ]
