# Receipts

A Solana token due-diligence agent where **every number has a receipt**.
Built for the CoinGecko x Superteam "Long Tail" hackathon (AI Agents track).

Give it a Solana mint address (or a CoinGecko coin id). It fetches facts from the
**CoinGecko API** and **Solana JSON-RPC**, runs eight risk checks, and prints a score.
Each check lists the exact evidence keys it used, and each evidence record shows its
source, endpoint, parameters, fetch time (UTC) and a raw excerpt of the response.

## Why "receipts"

Token reports (and LLM summaries) are easy to fake or hallucinate. Here nothing enters
a report unless it is an `Evidence` record. If an endpoint fails or needs a key, that is
recorded as evidence of `unavailable`, the dependent check becomes `unknown`, and it is
excluded from the score (the report says "N of 8 checks assessed"). Nothing is invented.

The optional LLM narrative is guarded: a validator extracts every number from the text
and rejects the narrative (falling back to a deterministic template) if any number does
not match an Evidence value (rounding to the digits written is allowed).

## Try it in 60 seconds

```bash
git clone https://github.com/PrajwalSaggurthi/receipts-solana.git && cd receipts-solana
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export COINGECKO_API_KEY=your_key COINGECKO_API_PLAN=pro   # plan: pro or demo; SOLANA_RPC_URL optional
.venv/bin/python -m receipts EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm --md   # WIF; any Solana mint works
.venv/bin/uvicorn receipts.app:app                                                  # web page: http://127.0.0.1:8000
```

Without a key the CoinGecko on-chain checks show as `unknown` instead of failing. Demo script: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Quickstart

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m receipts JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --md
.venv/bin/python -m receipts jupiter-exchange-solana --json     # CoinGecko coin id also works
.venv/bin/python -m receipts <mint> --md --cache                # cache responses in .cache/ (dev)
.venv/bin/uvicorn receipts.app:app                              # web UI at http://127.0.0.1:8000
.venv/bin/python -m pytest                                      # tests, no network
```

Environment variables (all optional, never printed or cached):

| variable | effect |
|---|---|
| `COINGECKO_API_KEY` | see Configuration; the on-chain (GeckoTerminal) endpoints need it |
| `SOLANA_RPC_URL` | RPC endpoint, default `https://api.mainnet-beta.solana.com` |
| `ANTHROPIC_API_KEY` | enables the LLM narrative (model `claude-haiku-5-5`); otherwise a template is used |
| `RECEIPTS_CACHE_DIR` | disk cache directory for upstream responses |

## Configuration

Read from environment variables only (never printed, logged or cached; the key is sent as a header and is not part of any URL, evidence record or cache file):

| variable | meaning |
|---|---|
| `COINGECKO_API_KEY` | CoinGecko API key (optional; needed for on-chain endpoints) |
| `COINGECKO_API_PLAN` | `pro` or `demo` (default `demo`). `pro` uses `https://pro-api.coingecko.com/api/v3` with header `x-cg-pro-api-key`; `demo` uses `https://api.coingecko.com/api/v3` with `x-cg-demo-api-key` |
| `SOLANA_RPC_URL` | Solana JSON-RPC endpoint (default: public mainnet-beta) |

## How we use the CoinGecko API

Base `https://api.coingecko.com/api/v3`; 429 responses are retried with backoff
(honouring `Retry-After`).

| Endpoint | Fields used (evidence keys) |
|---|---|
| `/coins/solana/contract/{mint}` | `id`, `name`, `symbol`, `market_data.current_price.usd` (`coingecko.price_usd`), `market_data.market_cap.usd`, `market_data.fully_diluted_valuation.usd` (`coingecko.fdv_usd`), `market_data.total_volume.usd` (`coingecko.volume_24h_usd`) |
| `/onchain/networks/solana/tokens/{mint}` | `total_reserve_in_usd` (`onchain.liquidity_usd_total`, token-level liquidity across all pools), `fdv_usd`, `price_usd` |
| `/onchain/networks/solana/tokens/{mint}/pools` | **page 1 only (up to 20 pools, CoinGecko's default page size)**: sums of `reserve_in_usd` (`pool.liquidity_usd_sum`) and `volume_usd.h24` (`pool.volume_24h_usd_sum`) over those pools, `pool.count`, top pool's share (`pool.top_share_pct`); for the top pool: `base/quote_token_price_usd` (`pool.price_usd`), `pool_created_at` (`pool.age_days`), name |
| `/coins/{id}` | only when a coin id is given: `platforms.solana` to resolve the mint |

CoinGecko data drives these checks: liquidity / FDV, 24h volume / liquidity,
CoinGecko price vs pool price, and pool age.

## How we use Solana

JSON-RPC over HTTPS (`SOLANA_RPC_URL`). The RPC URL is never stored in evidence.

| Method | Fields used |
|---|---|
| `getAccountInfo` (`jsonParsed`) on the mint | `data.program` (`spl-token` vs `spl-token-2022`), `info.mintAuthority`, `info.freezeAuthority`, `info.supply`, `info.decimals`, `info.extensions[]` (e.g. `permanentDelegate`, `transferFeeConfig` with `newerTransferFee.transferFeeBasisPoints`) |
| `getTokenLargestAccounts` | top-10 token account balances / supply = `holders.top10_share_pct` |
| `getMultipleAccounts` (`jsonParsed`) on those 10 accounts | token-account `owner`; owners that are off the ed25519 curve (PDAs, e.g. AMM/vault/vesting programs, tested in pure Python in `receipts/curve.py`) are excluded in `holders.top10_share_excl_programs_pct` |

Solana data drives: mint authority renounced, freeze authority set, risky Token-2022
extensions, top-10 concentration.

## Checks

Each returns pass / warn / fail / unknown with the evidence keys it cites. Score = (pass=1, warn=0.5,
fail=0) averaged over assessed checks, scaled to 100. Thresholds live in `receipts/checks.py`.

| Check | Rule | Why |
|---|---|---|
| Mint authority | pass if none, fail if set | a live authority can mint new supply |
| Freeze authority | pass if none, warn if set | issuer can freeze holder accounts |
| Token-2022 extensions | fail: `permanentDelegate`, `nonTransferable`; warn: `transferFeeConfig`, `transferHook`, `defaultAccountState`, `pausableConfig`, `confidentialTransferMint`, `mintCloseAuthority` | these let the issuer seize, block or tax transfers |
| Top-10 holders | pass < 30%, warn < 50%, fail >= 50% of supply, using `holders.top10_share_pct` | concentration risk. Counts token accounts, incl. pools/exchanges/vesting; the excl.-programs figure is shown next to it but does not change the status |
| Liquidity / FDV | liquidity = token-level total across pools (`onchain.liquidity_usd_total`; falls back to the pool sum). Pass if >= $5M regardless of ratio, or ratio >= 5%. Otherwise warn if ratio >= 1% or liquidity >= $1M; fail only if ratio < 1% and liquidity < $1M | a large cap cannot be judged by ratio alone, but very thin liquidity against a big FDV is exit risk |
| 24h DEX volume / DEX liquidity | `pool.volume_24h_usd_sum` / `pool.liquidity_usd_sum` over the same pools (page 1). Pass <= 3x, warn <= 10x, fail > 10x | like with like: on-chain volume vs on-chain liquidity, both pool totals (the pool's `reserve_in_usd`, not one token's side). CoinGecko's aggregated CEX+DEX volume (`coingecko.volume_24h_usd`) is shown as evidence but never divided by DEX liquidity. Very high turnover can mean wash trading |
| CoinGecko price vs pool price | pass <= 2%, warn <= 10%, fail > 10% difference | a big gap means a stale or manipulated pool |
| Pool age | fail < 7 days, warn < 30 days, pass otherwise (top pool) | brand-new pools are where rugs happen |

Why two liquidity numbers differ: CoinGecko documents `total_reserve_in_usd` as the reserve of the requested token only across all its pools, "not both tokens in a pair" ([Token Data by Token Address](https://docs.coingecko.com/reference/token-data-contract-address)). The pool `reserve_in_usd` is the pool total ([Top Pools by Token Address](https://docs.coingecko.com/reference/top-pools-contract-address)), so it also includes the quote-token side (that page does not spell this out). Its page-1 sum can therefore exceed the token-level figure (e.g. Jellykit $130,330 vs $35,858). Liquidity / FDV uses the token-level figure; the volume check uses pool totals on both sides of its ratio.

## Limitations

- Public CoinGecko without a key: the `/onchain/...` endpoints returned HTTP 401 in our live run, so
  liquidity, pool price and pool age checks are `unknown` until `COINGECKO_API_KEY` is set.
- The public Solana RPC rate-limits `getTokenLargestAccounts` (HTTP 429 in our live run). Use your own `SOLANA_RPC_URL`.
- Top-10 share counts token accounts, which can be liquidity pools, exchanges or vaults, not people. The excl.-programs figure removes PDA-owned accounts only; centralised-exchange wallets and team wallets are on-curve and still counted.
- Pool sums use one page of pools (up to 20), so for tokens with more pools the sum can be below the token-level total.
- A live authority (e.g. USDC's mint authority) is flagged by design; that is a trust assumption, not necessarily a scam.
- Test fixtures in `tests/fixtures` are synthetic, shaped after the documented API responses.
- Not financial advice. The tool only reads public data; it never places orders or moves funds.

## License

MIT
