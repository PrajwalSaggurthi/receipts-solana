from receipts import checks as C
from receipts.evidence import Evidence, EvidenceStore


def store(**kv):
    s = EvidenceStore()
    for k, v in kv.items():
        s.add(Evidence(k.replace("__", "."), v, "", "coingecko", "/x"))
    return s


def test_mint_authority():
    assert C.mint_authority(store(mint__authority=None)).status == C.PASS
    assert C.mint_authority(store(mint__authority="Abc")).status == C.FAIL
    assert C.mint_authority(store()).status == C.UNKNOWN


def test_freeze_authority():
    assert C.freeze_authority(store(mint__freeze_authority=None)).status == C.PASS
    assert C.freeze_authority(store(mint__freeze_authority="Abc")).status == C.WARN


def test_extensions():
    assert C.token_extensions(store(mint__program="spl-token")).status == C.PASS
    ok = store(mint__program="spl-token-2022", mint__extensions=["metadataPointer"])
    assert C.token_extensions(ok).status == C.PASS
    warn = store(mint__program="spl-token-2022", mint__extensions=["transferFeeConfig"])
    assert C.token_extensions(warn).status == C.WARN
    bad = store(mint__program="spl-token-2022", mint__extensions=["permanentDelegate", "transferFeeConfig"])
    assert C.token_extensions(bad).status == C.FAIL


def test_top10():
    f = lambda v: C.top10_concentration(store(holders__top10_share_pct=v)).status
    assert (f(10), f(40), f(80)) == (C.PASS, C.WARN, C.FAIL)
    assert f(29.9) == C.PASS and f(50) == C.FAIL


def test_liquidity_fdv_and_fallbacks():
    f = lambda liq, fdv: C.liquidity_fdv(store(onchain__liquidity_usd=liq, coingecko__fdv_usd=fdv))
    assert f(5, 1000).status == C.FAIL  # 0.5%
    assert f(30, 1000).status == C.WARN  # 3%
    assert f(100, 1000).status == C.PASS
    c = C.liquidity_fdv(store(pool__liquidity_usd=100, onchain__fdv_usd=1000))
    assert c.status == C.PASS and c.evidence_keys == ["pool.liquidity_usd", "onchain.fdv_usd"]
    assert C.liquidity_fdv(store(onchain__liquidity_usd=1)).status == C.UNKNOWN


def test_volume_liquidity():
    f = lambda v: C.volume_liquidity(store(coingecko__volume_24h_usd=v, onchain__liquidity_usd=100)).status
    assert (f(100), f(500), f(2000)) == (C.PASS, C.WARN, C.FAIL)


def test_price_divergence():
    f = lambda p: C.price_divergence(store(coingecko__price_usd=1.0, pool__price_usd=p)).status
    assert (f(1.01), f(1.05), f(1.5)) == (C.PASS, C.WARN, C.FAIL)
    assert C.price_divergence(store(coingecko__price_usd=1.0)).status == C.UNKNOWN


def test_pool_age():
    f = lambda d: C.pool_age(store(pool__age_days=d)).status
    assert (f(3), f(10), f(90)) == (C.FAIL, C.WARN, C.PASS)


def test_score_ignores_unknown():
    mk = lambda st: C.Check("a", "a", st, "")
    assert C.score([mk(C.PASS), mk(C.FAIL), mk(C.UNKNOWN)]) == 50
    assert C.score([mk(C.WARN)]) == 50
    assert C.score([mk(C.UNKNOWN)]) is None


def test_every_check_cites_keys(risky_store):
    for c in C.run_checks(risky_store):
        assert c.evidence_keys and all(risky_store.has(k) for k in c.evidence_keys)
