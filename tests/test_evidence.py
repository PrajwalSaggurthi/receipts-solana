import httpx
import pytest

from receipts.collect import collect
from receipts.http import CoinGecko, Http, SolanaRpc

from conftest import MINT, NOW, make_http


def build(query=MINT, **kw):
    h = make_http(**kw)
    return collect(query, CoinGecko(h, api_key=None), SolanaRpc(h, url="http://rpc.invalid"))


def test_evidence_values_and_provenance(risky_store):
    s = risky_store
    assert s.value("coingecko.price_usd") == 0.01
    assert s.value("onchain.liquidity_usd_total") == 60000.5
    assert s.value("pool.liquidity_usd") == 50000.5  # top pool by liquidity chosen
    assert s.value("pool.liquidity_usd_sum") == 51000.5
    assert s.value("pool.volume_24h_usd_sum") == 1_600_000.0
    assert s.value("pool.count") == 2
    assert s.value("pool.top_share_pct") == round(50000.5 / 51000.5 * 100, 4)
    assert s.value("pool.age_days") == 3
    assert s.value("mint.supply") == 1_000_000_000
    assert s.value("holders.top10_share_pct") == 62.0
    assert s.value("holders.top10_share_excl_programs_pct") == 32.0  # Holder0+Holder1 (30%) are PDA-owned
    assert s.value("holders.top10_program_owned_count") == 2
    o = s.get("holders.top10_share_excl_programs_pct")
    assert o.endpoint == "getMultipleAccounts" and '"on_curve":false' in o.raw_excerpt
    assert s.value("mint.authority").startswith("Auth")
    e = s.get("pool.liquidity_usd")
    assert e.source == "coingecko" and e.endpoint.endswith("/pools") and e.fetched_at == NOW
    assert "reserve_in_usd" in e.raw_excerpt
    r = s.get("holders.top10_share_pct")
    assert r.source == "solana-rpc" and r.endpoint == "getTokenLargestAccounts"
    assert "Holder9" in r.raw_excerpt and "Holder10" not in r.raw_excerpt


def test_token2022_extensions():
    _, s = build(mint_fixture="rpc_mint_2022.json")
    assert s.value("mint.program") == "spl-token-2022"
    assert set(s.value("mint.extensions")) == {"permanentDelegate", "transferFeeConfig"}
    assert s.value("mint.transfer_fee_bps") == 250


def test_unavailable_is_evidence_not_invention():
    _, s = build(failing=("/onchain/",))
    assert s.value("coingecko.onchain.status") == "unavailable"
    assert s.value("pool.status") == "unavailable"
    assert not s.has("onchain.liquidity_usd_total")
    assert "401" in s.get("pool.status").raw_excerpt


def test_resolve_coin_id():
    mint, s = build("demo-coin")
    assert mint == MINT and s.value("coingecko.resolved_mint") == MINT


def test_bad_input_rejected():
    with pytest.raises(ValueError):
        build("../etc/passwd")


def test_429_backoff_then_success():
    n = {"c": 0}
    sleeps = []

    def handler(req):
        n["c"] += 1
        return httpx.Response(429, headers={"retry-after": "2"}) if n["c"] < 3 else httpx.Response(200, json={"ok": 1})

    h = Http(client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=sleeps.append, clock=lambda: NOW)
    r = h.request("GET", "https://x.invalid/a")
    assert r.ok and n["c"] == 3 and sleeps == [2.0, 2.0]


def test_429_gives_up():
    h = Http(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429))),
             sleep=lambda s: None, clock=lambda: NOW, retries=2)
    r = h.request("GET", "https://x.invalid/a")
    assert not r.ok and r.error == "HTTP 429"


def test_api_key_header_and_disk_cache(tmp_path):
    seen = []

    def handler(req):
        seen.append(req.headers.get("x-cg-demo-api-key"))
        return httpx.Response(200, json={"a": 1})

    h = Http(client=httpx.Client(transport=httpx.MockTransport(handler)), cache_dir=tmp_path, clock=lambda: NOW)
    cg = CoinGecko(h, api_key="secret-key")
    cg.get("/x")
    cg.get("/x")
    assert seen == ["secret-key"]  # second call served from cache
    assert "secret-key" not in "".join(p.read_text() for p in tmp_path.iterdir())


def test_owner_lookup_failure_keeps_top10_only():
    _, s = build(failing=("getMultipleAccounts",))
    assert s.value("holders.top10_share_pct") == 62.0
    assert not s.has("holders.top10_share_excl_programs_pct")
    assert s.value("holders.owners.status") == "unavailable"
