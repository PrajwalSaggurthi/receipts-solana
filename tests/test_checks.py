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
    f = lambda liq, fdv: C.liquidity_fdv(store(onchain__liquidity_usd_total=liq, coingecko__fdv_usd=fdv))
    assert f(5, 1000).status == C.FAIL  # 0.5%, tiny liquidity
    assert f(30, 1000).status == C.WARN  # 3%
    assert f(100, 1000).status == C.PASS  # 10%
    # large caps: ratio is low but absolute liquidity is meaningful
    assert f(3_400_000, 1_500_000_000).status == C.WARN  # 0.23%, >= $1M
    assert f(5_000_000, 1_500_000_000).status == C.PASS  # >= $5M regardless of ratio
    assert f(999_999, 1_500_000_000).status == C.FAIL
    c = C.liquidity_fdv(store(pool__liquidity_usd_sum=100, onchain__fdv_usd=1000))
    assert c.status == C.PASS and c.evidence_keys == ["pool.liquidity_usd_sum", "onchain.fdv_usd"]
    assert C.liquidity_fdv(store(onchain__liquidity_usd_total=1)).status == C.UNKNOWN


def test_volume_liquidity_uses_like_with_like():
    f = lambda v: C.volume_liquidity(store(pool__volume_24h_usd_sum=v, pool__liquidity_usd_sum=100, pool__count=3))
    assert (f(100).status, f(500).status, f(2000).status) == (C.PASS, C.WARN, C.FAIL)
    # CoinGecko's aggregated CEX+DEX volume must not be divided by DEX liquidity
    c = C.volume_liquidity(store(coingecko__volume_24h_usd=10**9, onchain__liquidity_usd_total=100))
    assert c.status == C.UNKNOWN


def test_top10_label_and_exclusion():
    c = C.top10_concentration(store(holders__top10_share_pct=60.0))
    assert "incl. pools/exchanges/vesting" in c.detail and c.status == C.FAIL
    c = C.top10_concentration(store(holders__top10_share_pct=60.0, holders__top10_share_excl_programs_pct=20.0,
                                    holders__top10_program_owned_count=4))
    assert "20.0% excluding 4 program-owned" in c.detail
    assert c.evidence_keys == ["holders.top10_share_pct", "holders.top10_share_excl_programs_pct"]


def test_on_curve():
    from receipts.curve import is_on_curve
    assert is_on_curve("6x5SYnLroiN7WYq8NQYU9KHcH4YjpBbwpUfVu3EB7ieH")  # compressed Ed25519 base point
    assert not is_on_curve("5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1")  # Raydium authority PDA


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
