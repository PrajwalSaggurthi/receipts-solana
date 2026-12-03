from receipts.checks import run_checks
from receipts.evidence import Evidence, EvidenceStore
from receipts.narrative import extract_numbers, summarize, template, validate


def S():
    s = EvidenceStore()
    for k, v in [("price", 0.4521), ("mcap", 1_234_567_890.0), ("top10", 45.27), ("decimals", 6)]:
        s.add(Evidence(k, v, "", "coingecko", "/x"))
    return s


def test_accepts_matching_numbers_with_rounding():
    s = S()
    for ok in ["Price is $0.4521.", "Price about $0.45.", "Market cap $1.23 billion.", "Cap is $1,234,567,890.",
               "Top holders hold 45.3% of supply.", "Holders own 45%.", "6 decimals"]:
        assert validate(ok, s) == [], ok


def test_rejects_wrong_numbers():
    s = S()
    assert validate("Price is $0.55.", s) == ["$0.55"]
    assert validate("Top holders own 60% of supply", s) == ["60%"]
    assert validate("Market cap $2 billion", s)


def test_ignores_addresses_and_token2022():
    s = S()
    txt = "Mint So11111111111111111111111111111111111111112 uses Token-2022; top-10 hold 45.27%"
    assert validate(txt, s) == []


def test_extract_numbers_tolerance():
    (raw, v, tol), = extract_numbers("$1.2 million")
    assert v == 1_200_000 and 49_000 < tol < 51_000


def test_llm_rejected_falls_back_to_template(risky_store):
    checks = run_checks(risky_store)
    text, src = summarize(risky_store, checks, llm=lambda p: "The price is $9.99 and mcap is 77%.")
    assert text == template(risky_store, checks) and src.startswith("template (llm rejected")


def test_llm_accepted(risky_store):
    checks = run_checks(risky_store)
    text, src = summarize(risky_store, checks, llm=lambda p: "Top holders own 62% of supply; price $0.01.")
    assert src == "llm" and "62%" in text


def test_llm_error_falls_back(risky_store):
    def boom(p):
        raise RuntimeError("x")
    assert summarize(risky_store, run_checks(risky_store), llm=boom)[1].startswith("template (llm failed")


def test_no_key_uses_template(risky_store, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert summarize(risky_store, run_checks(risky_store))[1] == "template"


def test_template_passes_own_validator(risky_store):
    assert validate(template(risky_store, run_checks(risky_store)), risky_store) == []
