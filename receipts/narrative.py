"""Narrative: deterministic template, or an optional LLM summary that must pass a number validator."""
from __future__ import annotations

import os
import re
from typing import Callable

from .checks import FAIL, PASS, WARN, Check
from .evidence import EvidenceStore

MODEL = "claude-haiku-5-5"

_IGNORE = [
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),  # base58 addresses
    re.compile(r"token-?2022", re.I),
    re.compile(r"top[- ]?10", re.I),
]
_NUM = re.compile(
    r"(?<![\w.])\$?(\d[\d,]*(?:\.\d+)?)\s*(%|trillion|billion|million|thousand|bn|[kmbt])?(?![\w])",
    re.I,
)
_SCALE = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9,
          "b": 1e9, "trillion": 1e12, "t": 1e12}


def extract_numbers(text: str) -> list[tuple[str, float, float]]:
    """Return (as written, value, tolerance). Tolerance is half a unit of the last digit written."""
    for pat in _IGNORE:
        text = pat.sub(" ", text)
    out = []
    for m in _NUM.finditer(text):
        raw = m.group(1).replace(",", "")
        scale = _SCALE.get((m.group(2) or "").lower(), 1.0)
        dec = len(raw.split(".")[1]) if "." in raw else 0
        out.append((m.group(0).strip(), float(raw) * scale, 0.5 * 10 ** -dec * scale * 1.0001))
    return out


def validate(text: str, store: EvidenceStore) -> list[str]:
    """Numbers in text that match no Evidence value (rounding allowed). Empty list = valid."""
    nums = [abs(n) for n in store.numbers()]
    return [raw for raw, v, tol in extract_numbers(text)
            if not any(abs(v - n) <= tol + 1e-12 for n in nums)]


def _usd(v: float) -> str:
    return f"${v:,.2f}" if v >= 1 else f"${v:.6g}"


def template(store: EvidenceStore, checks: list[Check]) -> str:
    name, sym = store.value("coingecko.name"), store.value("coingecko.symbol")
    head = f"{name} ({str(sym).upper()})" if name else "This token"
    facts = []
    for key, label in [("coingecko.price_usd", "price"), ("coingecko.market_cap_usd", "market cap"),
                       ("coingecko.fdv_usd", "FDV"), ("onchain.liquidity_usd_total", "total liquidity"),
                       ("pool.liquidity_usd_sum", "liquidity in sampled pools")]:
        if key == "pool.liquidity_usd_sum" and store.has("onchain.liquidity_usd_total"):
            continue
        if store.has(key):
            facts.append(f"{label} {_usd(store.value(key))}")
    parts = [f"{head}: " + (", ".join(facts) if facts else "no market data available") + "."]
    for status, word in [(FAIL, "Failed checks"), (WARN, "Warnings"), (PASS, "Passed")]:
        names = [c.title for c in checks if c.status == status]
        if names:
            parts.append(f"{word}: {', '.join(names)}.")
    unk = [c.title for c in checks if c.status == "unknown"]
    if unk:
        parts.append(f"Unavailable (not assessed): {', '.join(unk)}.")
    return " ".join(parts)


def _anthropic_llm(prompt: str) -> str:
    import anthropic  # key is read from ANTHROPIC_API_KEY by the SDK; never printed

    msg = anthropic.Anthropic().messages.create(
        model=MODEL, max_tokens=400,
        system=("You summarise a Solana token risk report in 3-5 plain sentences. Use ONLY numbers that appear "
                "verbatim in the evidence list. Do not mention dates, scores, or any number not listed."),
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()


def _prompt(store: EvidenceStore, checks: list[Check]) -> str:
    ev = "\n".join(f"- {e.key} = {e.value} {e.unit}" for e in store.all() if e.key.count(".") and
                   not e.key.endswith("raw"))
    ck = "\n".join(f"- {c.title}: {c.status}. {c.detail}" for c in checks)
    return f"Evidence:\n{ev}\n\nChecks:\n{ck}"


def summarize(store: EvidenceStore, checks: list[Check],
              llm: Callable[[str], str] | None = None) -> tuple[str, str]:
    """Return (text, source). source: 'llm' | 'template' | 'template (llm rejected: ...)'."""
    base = template(store, checks)
    if llm is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            return base, "template"
        llm = _anthropic_llm
    try:
        text = llm(_prompt(store, checks))
    except Exception as e:  # SDK/network failure: fall back, say why (type only, no secrets)
        return base, f"template (llm failed: {type(e).__name__})"
    if not text:
        return base, "template (llm rejected: empty)"
    bad = validate(text, store)
    if bad:
        return base, f"template (llm rejected: unmatched numbers {', '.join(bad[:5])})"
    return text, "llm"
