"""Risk checks. Each reads only Evidence and cites the keys it used."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable

from .evidence import EvidenceStore

PASS, WARN, FAIL, UNKNOWN = "pass", "warn", "fail", "unknown"
MIN_POOL_AGE_DAYS = 30

FAIL_EXT = {"permanentDelegate", "nonTransferable"}
WARN_EXT = {"transferFeeConfig", "transferHook", "defaultAccountState", "pausableConfig",
            "confidentialTransferMint", "mintCloseAuthority"}


@dataclass
class Check:
    id: str
    title: str
    status: str
    detail: str
    evidence_keys: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _unknown(id_: str, title: str, keys: list[str]) -> Check:
    return Check(id_, title, UNKNOWN, "Not enough evidence (data unavailable).", keys)


def mint_authority(s: EvidenceStore) -> Check:
    k = ["mint.authority"]
    if not s.has(k[0]):
        return _unknown("mint_authority", "Mint authority renounced", k)
    v = s.value(k[0])
    if v is None:
        return Check("mint_authority", "Mint authority renounced", PASS, "No mint authority; supply is fixed.", k)
    return Check("mint_authority", "Mint authority renounced", FAIL, f"Mint authority {v} can create new supply.", k)


def freeze_authority(s: EvidenceStore) -> Check:
    k = ["mint.freeze_authority"]
    if not s.has(k[0]):
        return _unknown("freeze_authority", "No freeze authority", k)
    v = s.value(k[0])
    if v is None:
        return Check("freeze_authority", "No freeze authority", PASS, "No freeze authority.", k)
    return Check("freeze_authority", "No freeze authority", WARN, f"Freeze authority {v} can freeze holder accounts.", k)


def token_extensions(s: EvidenceStore) -> Check:
    k = ["mint.program", "mint.extensions"]
    t = "Token-2022 extensions"
    if not s.has("mint.program"):
        return _unknown("extensions", t, k)
    if s.value("mint.program") != "spl-token-2022":
        return Check("extensions", t, PASS, "Classic SPL Token program; no extensions.", k)
    names = set(s.value("mint.extensions") or [])
    bad, meh = names & FAIL_EXT, names & WARN_EXT
    if bad:
        return Check("extensions", t, FAIL, f"High-risk extensions: {', '.join(sorted(bad))}.", k)
    if meh:
        keys = k + (["mint.transfer_fee_bps"] if s.has("mint.transfer_fee_bps") else [])
        return Check("extensions", t, WARN, f"Extensions to review: {', '.join(sorted(meh))}.", keys)
    return Check("extensions", t, PASS, "Token-2022 with no risky extensions.", k)


def top10_concentration(s: EvidenceStore) -> Check:
    k = ["holders.top10_share_pct"]
    t = "Top-10 holder concentration"
    if not s.has(k[0]):
        return _unknown("top10", t, k)
    v = s.value(k[0])
    st = PASS if v < 30 else WARN if v < 50 else FAIL
    txt = f"Top 10 token accounts (incl. pools/exchanges/vesting) hold {v:.1f}% of supply"
    ex = "holders.top10_share_excl_programs_pct"
    if s.has(ex):
        k.append(ex)
        txt += (f"; {s.value(ex):.1f}% excluding {s.value('holders.top10_program_owned_count')} "
                "program-owned (PDA) accounts. Status uses the full figure")
    return Check("top10", t, st, txt + ".", k)


# Thresholds (documented in README "Checks").
LIQ_PASS_USD = 5_000_000  # deep enough in absolute terms, ratio ignored
LIQ_THIN_USD = 1_000_000  # at or above this, a low ratio is a warning, not a failure


def _liq_key(s: EvidenceStore) -> str | None:
    return next((x for x in ("onchain.liquidity_usd_total", "pool.liquidity_usd_sum") if s.has(x)), None)


def liquidity_fdv(s: EvidenceStore) -> Check:
    t = "Liquidity / FDV"
    liq_k = _liq_key(s)
    fdv_k = next((x for x in ("coingecko.fdv_usd", "onchain.fdv_usd") if s.has(x)), None)
    if not liq_k or not fdv_k or not s.value(fdv_k):
        return _unknown("liq_fdv", t, [liq_k or "onchain.liquidity_usd_total", fdv_k or "coingecko.fdv_usd"])
    liq = s.value(liq_k)
    r = liq / s.value(fdv_k) * 100
    if liq >= LIQ_PASS_USD:
        st = PASS
    elif r >= 5:
        st = PASS
    elif r >= 1 or liq >= LIQ_THIN_USD:
        st = WARN
    else:
        st = FAIL
    note = f" (total across pools, ${liq:,.0f})"
    return Check("liq_fdv", t, st, f"Liquidity is {r:.2f}% of FDV{note}.", [liq_k, fdv_k])


def volume_liquidity(s: EvidenceStore) -> Check:
    """On-chain DEX volume over the same pools as the liquidity sum; CoinGecko's CEX+DEX volume is not used."""
    t = "24h DEX volume / DEX liquidity"
    k = ["pool.volume_24h_usd_sum", "pool.liquidity_usd_sum"]
    if not all(s.has(x) for x in k) or not s.value(k[1]):
        return _unknown("vol_liq", t, k)
    r = s.value(k[0]) / s.value(k[1])
    st = FAIL if r > 10 else WARN if r > 3 else PASS
    return Check("vol_liq", t, st,
                 f"24h on-chain volume is {r:.2f}x the liquidity of the same {s.value('pool.count')} pools "
                 "(very high turnover can mean wash trading).", k)


def price_divergence(s: EvidenceStore) -> Check:
    k = ["coingecko.price_usd", "pool.price_usd"]
    t = "CoinGecko price vs pool price"
    if not all(s.has(x) for x in k) or not s.value(k[0]):
        return _unknown("price_div", t, k)
    d = abs(s.value(k[0]) - s.value(k[1])) / s.value(k[0]) * 100
    st = PASS if d <= 2 else WARN if d <= 10 else FAIL
    return Check("price_div", t, st, f"Prices differ by {d:.2f}%.", k)


def pool_age(s: EvidenceStore) -> Check:
    k = ["pool.age_days"]
    t = "Pool age"
    if not s.has(k[0]):
        return _unknown("pool_age", t, k)
    v = s.value(k[0])
    st = FAIL if v < 7 else WARN if v < MIN_POOL_AGE_DAYS else PASS
    return Check("pool_age", t, st, f"Top pool is {v} days old.", k)


ALL: list[Callable[[EvidenceStore], Check]] = [
    mint_authority, freeze_authority, token_extensions, top10_concentration,
    liquidity_fdv, volume_liquidity, price_divergence, pool_age,
]


def run_checks(s: EvidenceStore) -> list[Check]:
    return [f(s) for f in ALL]


def score(checks: list[Check]) -> int | None:
    """0-100: pass=1, warn=0.5, fail=0 over checks with evidence; None if none known."""
    known = [c for c in checks if c.status != UNKNOWN]
    if not known:
        return None
    pts = sum({PASS: 1.0, WARN: 0.5, FAIL: 0.0}[c.status] for c in known)
    return round(pts / len(known) * 100)
