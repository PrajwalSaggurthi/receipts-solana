"""Evidence layer: turn CoinGecko and Solana RPC responses into Evidence records."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .evidence import Evidence, EvidenceStore, excerpt
from urllib.parse import quote

from .http import CoinGecko, Resp, SolanaRpc
from .validate import InvalidInput, is_mint, validate_coin_id, validate_mint

COIN_PARAMS = {"localization": "false", "tickers": "false", "community_data": "false",
               "developer_data": "false", "sparkline": "false"}


class _Call:
    """One upstream call; stamps every Evidence it produces with its provenance."""

    def __init__(self, store: EvidenceStore, source: str, endpoint: str, params: dict, resp: Resp):
        self.store, self.source, self.endpoint = store, source, endpoint
        self.params, self.resp = params, resp

    def ev(self, key: str, value: Any, unit: str, raw: Any) -> None:
        self.store.add(Evidence(key, value, unit, self.source, self.endpoint,
                                self.params, self.resp.fetched_at, excerpt(raw)))

    def unavailable(self, prefix: str, reason: str | None = None) -> None:
        self.ev(f"{prefix}.status", "unavailable", "", {"error": reason or self.resp.error})


def _num(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _get(d: Any, *path: str) -> Any:
    for p in path:
        d = d.get(p) if isinstance(d, dict) else None
    return d


def resolve_mint(query: str, cg: CoinGecko, store: EvidenceStore) -> str | None:
    """Accept a mint address or a CoinGecko coin id; return the Solana mint."""
    if is_mint(query):
        return query
    try:
        validate_coin_id(query)
    except InvalidInput:
        raise InvalidInput("input is neither a valid Solana mint address nor a CoinGecko coin id") from None
    path = f"/coins/{quote(query, safe='')}"
    r = cg.get(path, COIN_PARAMS)
    c = _Call(store, "coingecko", path, COIN_PARAMS, r)
    if not r.ok:
        c.unavailable("coingecko.resolve")
        return None
    mint = _get(r.body, "platforms", "solana")
    if not mint or not is_mint(str(mint)):
        c.ev("coingecko.resolve.status", "unavailable", "", {"platforms.solana": mint})
        return None
    c.ev("coingecko.resolved_mint", mint, "", {"platforms": {"solana": mint}})
    return mint


def collect_coingecko(mint: str, cg: CoinGecko, store: EvidenceStore) -> None:
    q = quote(validate_mint(mint), safe="")
    path = f"/coins/solana/contract/{q}"
    r = cg.get(path, COIN_PARAMS)
    c = _Call(store, "coingecko", path, COIN_PARAMS, r)
    if not r.ok:
        c.unavailable("coingecko.coin")
    else:
        b = r.body
        c.ev("coingecko.id", b.get("id"), "", {"id": b.get("id")})
        c.ev("coingecko.name", b.get("name"), "", {"name": b.get("name")})
        c.ev("coingecko.symbol", b.get("symbol"), "", {"symbol": b.get("symbol")})
        for key, p, unit in [
            ("coingecko.price_usd", ("current_price", "usd"), "usd"),
            ("coingecko.market_cap_usd", ("market_cap", "usd"), "usd"),
            ("coingecko.fdv_usd", ("fully_diluted_valuation", "usd"), "usd"),
            ("coingecko.volume_24h_usd", ("total_volume", "usd"), "usd"),
        ]:
            v = _num(_get(b, "market_data", *p))
            if v is not None:
                c.ev(key, v, unit, {"market_data." + ".".join(p): v})

    path = f"/onchain/networks/solana/tokens/{q}"
    r = cg.get(path)
    c = _Call(store, "coingecko", path, {}, r)
    if not r.ok:
        c.unavailable("coingecko.onchain")
    else:
        a = _get(r.body, "data", "attributes") or {}
        for key, field_, unit in [
            ("onchain.price_usd", "price_usd", "usd"),
            ("onchain.fdv_usd", "fdv_usd", "usd"),
            ("onchain.liquidity_usd", "total_reserve_in_usd", "usd"),
        ]:
            v = _num(a.get(field_))
            if v is not None:
                c.ev(key, v, unit, {field_: a.get(field_)})

    path = f"/onchain/networks/solana/tokens/{q}/pools"
    r = cg.get(path)
    c = _Call(store, "coingecko", path, {}, r)
    if not r.ok:
        c.unavailable("pool")
        return
    pools = [p for p in (r.body.get("data") or []) if isinstance(p, dict)]
    if not pools:
        c.ev("pool.status", "none_found", "", {"data": []})
        return
    top = max(pools, key=lambda p: _num(_get(p, "attributes", "reserve_in_usd")) or 0)
    a = top.get("attributes", {})
    c.ev("pool.name", a.get("name"), "", {"name": a.get("name"), "address": a.get("address")})
    c.ev("pool.count", len(pools), "pools", {"returned": len(pools)})
    liq = _num(a.get("reserve_in_usd"))
    if liq is not None:
        c.ev("pool.liquidity_usd", liq, "usd", {"reserve_in_usd": a.get("reserve_in_usd")})
    vol = _num(_get(a, "volume_usd", "h24"))
    if vol is not None:
        c.ev("pool.volume_24h_usd", vol, "usd", {"volume_usd.h24": _get(a, "volume_usd", "h24")})
    is_base = _get(top, "relationships", "base_token", "data", "id") == f"solana_{mint}"
    pf = "base_token_price_usd" if is_base else "quote_token_price_usd"
    price = _num(a.get(pf))
    if price is not None:
        c.ev("pool.price_usd", price, "usd", {pf: a.get(pf)})
    created = a.get("pool_created_at")
    try:
        age = (datetime.fromisoformat(r.fetched_at.replace("Z", "+00:00"))
               - datetime.fromisoformat(str(created).replace("Z", "+00:00"))).days
        c.ev("pool.age_days", age, "days", {"pool_created_at": created, "fetched_at": r.fetched_at})
    except ValueError:
        pass


def collect_solana(mint: str, rpc: SolanaRpc, store: EvidenceStore) -> None:
    validate_mint(mint)
    params = [mint, {"encoding": "jsonParsed"}]
    r = rpc.call("getAccountInfo", params)
    c = _Call(store, "solana-rpc", "getAccountInfo", {"mint": mint, "encoding": "jsonParsed"}, r)
    supply_raw = decimals = None
    if not r.ok:
        c.unavailable("mint")
    else:
        val = (r.body or {}).get("value")
        parsed = _get(val, "data", "parsed")
        if not isinstance(parsed, dict) or parsed.get("type") != "mint":
            c.ev("mint.status", "unavailable", "", {"error": "account missing or not a token mint"})
        else:
            info = parsed["info"]
            prog = val["data"].get("program")
            c.ev("mint.program", prog, "", {"data.program": prog, "owner": val.get("owner")})
            c.ev("mint.authority", info.get("mintAuthority"), "", {"mintAuthority": info.get("mintAuthority")})
            c.ev("mint.freeze_authority", info.get("freezeAuthority"), "",
                 {"freezeAuthority": info.get("freezeAuthority")})
            decimals = int(info.get("decimals", 0))
            supply_raw = int(info.get("supply", 0))
            c.ev("mint.decimals", decimals, "", {"decimals": decimals})
            c.ev("mint.supply", supply_raw / 10**decimals, "tokens",
                 {"supply": info.get("supply"), "decimals": decimals})
            exts = info.get("extensions") or []
            names = [e.get("extension") for e in exts if isinstance(e, dict)]
            c.ev("mint.extensions", names, "", exts)
            for e in exts:
                if e.get("extension") == "transferFeeConfig":
                    st = e.get("state", {})
                    fee = _get(st, "newerTransferFee", "transferFeeBasisPoints")
                    if fee is not None:
                        c.ev("mint.transfer_fee_bps", int(fee), "bps", {"newerTransferFee": st.get("newerTransferFee")})

    r = rpc.call("getTokenLargestAccounts", [mint])
    c = _Call(store, "solana-rpc", "getTokenLargestAccounts", {"mint": mint}, r)
    if not r.ok:
        c.unavailable("holders")
    elif supply_raw:
        rows = (r.body or {}).get("value") or []
        top = rows[:10]
        share = sum(int(x["amount"]) for x in top) / supply_raw * 100
        c.ev("holders.top10_share_pct", round(share, 4), "pct",
             [{"address": x["address"], "amount": x["amount"]} for x in top])
        if top:
            c.ev("holders.top1_share_pct", round(int(top[0]["amount"]) / supply_raw * 100, 4), "pct",
                 {"address": top[0]["address"], "amount": top[0]["amount"]})
    else:
        c.ev("holders.status", "unavailable", "", {"error": "supply unknown, cannot compute share"})


def collect(query: str, cg: CoinGecko, rpc: SolanaRpc) -> tuple[str | None, EvidenceStore]:
    store = EvidenceStore()
    mint = resolve_mint(query, cg, store)
    if mint:
        collect_coingecko(mint, cg, store)
        collect_solana(mint, rpc, store)
    return mint, store
