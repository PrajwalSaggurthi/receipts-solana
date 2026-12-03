import json
from pathlib import Path

import httpx
import pytest

from receipts.http import Http

FIX = Path(__file__).parent / "fixtures"
MINT = "So11111111111111111111111111111111111111112"
NOW = "2026-12-03T00:00:00Z"


def load(name):
    return json.loads((FIX / name).read_text())


def make_http(mint_fixture="rpc_mint_risky.json", failing=(), calls=None):
    """Http wired to recorded fixtures through httpx.MockTransport (no network)."""
    def handler(req: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(str(req.url))
        p = req.url.path
        if p.endswith("/pools"):
            name = "onchain_pools.json"
        elif "/onchain/" in p:
            name = "onchain_token.json"
        elif p.startswith("/api/v3/coins/"):
            name = "cg_contract.json"
        else:
            m = json.loads(req.content)["method"]
            name = {"getAccountInfo": mint_fixture, "getMultipleAccounts": "rpc_multiple.json"}.get(m, "rpc_largest.json")
        if any(f in p or f in str(req.content) for f in failing):
            return httpx.Response(401, json={"error": "needs key"})
        return httpx.Response(200, json=load(name))
    return Http(client=httpx.Client(transport=httpx.MockTransport(handler)),
                sleep=lambda s: None, clock=lambda: NOW)


@pytest.fixture
def risky_store():
    from receipts.collect import collect
    from receipts.http import CoinGecko, SolanaRpc
    h = make_http()
    return collect(MINT, CoinGecko(h, api_key=None), SolanaRpc(h, url="http://rpc.invalid"))[1]
