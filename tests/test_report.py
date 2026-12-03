import json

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
    assert c.get("/api/report", params={"q": "bad input!"}).status_code == 422
    xss = c.get("/", params={"q": "<script>"}).text
    assert "<script>" not in xss.split("<body>")[1]
