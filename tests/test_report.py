import json

import pytest

from fastapi.testclient import TestClient

from receipts.report import build_report

from conftest import MINT, make_http


def test_end_to_end_report_from_fixtures(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rep = build_report(MINT, make_http())
    st = {c.id: c.status for c in rep.checks}
    assert st == {"mint_authority": "fail", "freeze_authority": "warn", "extensions": "pass", "top10": "fail",
                  "liq_fdv": "fail", "vol_liq": "fail", "price_div": "fail", "pool_age": "fail"}
    assert rep.score == 19  # (1 pass + 0.5 warn) of 8 checks
    assert rep.narrative_source == "template" and "Demo Coin" in rep.narrative
    d = json.loads(json.dumps(rep.to_dict()))
    keys = {e["key"] for e in d["evidence"]}
    assert all(k in keys for c in d["checks"] for k in c["evidence_keys"])  # every receipt exists
    md = rep.to_markdown()
    assert "getTokenLargestAccounts" in md and "/pools" in md


def test_report_with_unavailable_data():
    rep = build_report(MINT, make_http(failing=("/onchain/",)))
    st = {c.id: c.status for c in rep.checks}
    assert st["pool_age"] == st["price_div"] == st["liq_fdv"] == "unknown"
    assert st["mint_authority"] == "fail"
    assert "Unavailable" in rep.narrative


def test_web_app(monkeypatch):
    import receipts.app as app_mod
    monkeypatch.setattr(app_mod, "Http", lambda: make_http())
    c = TestClient(app_mod.app)
    assert "Check token" in c.get("/").text
    page = c.get("/", params={"q": MINT}).text
    assert "<details>" in page and "getTokenLargestAccounts" in page
    assert c.get("/api/report", params={"q": MINT}).json()["mint"] == MINT
    assert c.get("/api/report", params={"q": "bad input!"}).status_code == 400
    xss = c.get("/", params={"q": "<script>"}).text
    assert "<script>" not in xss.split("<body>")[1]


JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
BAD = ["../simple/price?ids=bitcoin", "abc/def", "", "A" * 45, MINT[:-1] + "0", MINT[:-1] + "/",
       "Bitcoin", "a_b", "a." + "b" * 40, "x" * 101]


def test_valid_mints_pass():
    from receipts.validate import validate_mint
    for m in (JUP, USDC, MINT):
        assert validate_mint(m) == m


@pytest.mark.parametrize("bad", BAD)
def test_bad_input_rejected_without_http(bad, capsys):
    from receipts.__main__ import main
    import receipts.app as app_mod
    from receipts.collect import collect
    from receipts.http import CoinGecko, SolanaRpc
    calls = []
    h = make_http(calls=calls)
    with pytest.raises(ValueError):
        build_report(bad, h)
    with pytest.raises(ValueError):
        collect(bad, CoinGecko(h), SolanaRpc(h))
    if bad:
        assert main([bad]) == 2
        assert "error:" in capsys.readouterr().err
    app_mod_http = app_mod.Http
    app_mod.Http = lambda: h
    try:
        c = TestClient(app_mod.app)
        assert c.get("/api/report", params={"q": bad or " "}).status_code in (400, 422)
        if bad.strip():
            assert c.get("/", params={"q": bad}).status_code in (400, 422)
    finally:
        app_mod.Http = app_mod_http
    assert calls == []


def test_rpc_url_secret_never_leaks(monkeypatch, tmp_path):
    monkeypatch.setenv("SOLANA_RPC_URL", "https://user:pw@example.com/SECRETPATH/?api-key=SECRETQ")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    h = make_http()
    h.cache_dir = tmp_path
    rep = build_report(MINT, h)
    out = json.dumps(rep.to_dict()) + rep.to_markdown()
    import receipts.app as app_mod
    out += app_mod.render(rep)
    files = [f for f in tmp_path.rglob("*") if f.is_file()]
    assert files
    out += "".join(f.read_text() for f in files)
    assert "solana-rpc" in out
    for s in ("SECRETPATH", "SECRETQ", "pw@", "example.com"):
        assert s not in out
