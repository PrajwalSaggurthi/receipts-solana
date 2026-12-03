from __future__ import annotations

from dataclasses import dataclass

from .checks import Check, run_checks, score
from .collect import collect
from .evidence import Evidence, EvidenceStore
from .http import CoinGecko, Http, SolanaRpc, utcnow_iso
from .narrative import summarize


@dataclass
class Report:
    query: str
    mint: str | None
    generated_at: str
    score: int | None
    narrative: str
    narrative_source: str
    checks: list[Check]
    evidence: list[Evidence]

    @property
    def assessed(self) -> str:
        return f"{sum(c.status != 'unknown' for c in self.checks)} of {len(self.checks)}"

    def to_dict(self) -> dict:
        return {"query": self.query, "mint": self.mint, "generated_at": self.generated_at,
                "score": self.score, "checks_assessed": self.assessed, "narrative": self.narrative,
                "narrative_source": self.narrative_source,
                "checks": [c.to_dict() for c in self.checks],
                "evidence": [e.to_dict() for e in self.evidence]}

    def to_markdown(self) -> str:
        ev = {e.key: e for e in self.evidence}
        out = [f"# Receipts report: {self.mint or self.query}", "",
               f"Score: {self.score if self.score is not None else 'n/a'}/100 "
               f"({self.assessed} checks assessed; unavailable data is not scored) "
               f"(generated {self.generated_at})", "", self.narrative,
               f"_(narrative: {self.narrative_source})_", "", "## Checks", ""]
        for c in self.checks:
            out.append(f"- **{c.status.upper()}** {c.title}: {c.detail} Receipts: "
                       + ", ".join(f"`{k}`" for k in c.evidence_keys))
        out += ["", "## Receipts (evidence)", "",
                "| key | value | source | endpoint | fetched_at |", "|---|---|---|---|---|"]
        for e in ev.values():
            val = str(e.value).replace("|", "\\|")
            out.append(f"| `{e.key}` | {val} {e.unit} | {e.source} | `{e.endpoint}` | {e.fetched_at} |")
        return "\n".join(out) + "\n"


def build_report(query: str, http: Http | None = None, llm=None) -> Report:
    http = http or Http()
    mint, store = collect(query, CoinGecko(http), SolanaRpc(http))
    return assemble(query, mint, store, llm)


def assemble(query: str, mint: str | None, store: EvidenceStore, llm=None) -> Report:
    checks = run_checks(store)
    text, src = summarize(store, checks, llm)
    return Report(query, mint, utcnow_iso(), score(checks), text, src, checks, store.all())
