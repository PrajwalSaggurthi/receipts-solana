# Receipts: 2:45 demo script

Track: AI Agents. Total runtime 2:45 (limit 3:00). All outputs below were produced by real runs on 2026-12-03.
**Numbers will differ at recording time** (prices, liquidity, pool age move). Read what is on screen, not this page. If a check shows a different status when you record, say what the screen says.

Tokens used (both found with the project's own CoinGecko client, `/onchain/networks/solana/trending_pools`):
- Live run: dogwifhat (WIF) `EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm` (all 8 checks assessed)
- Risky long-tail: Jellykit (JELLYKIT) `As3rxG4S3zAfWiKfxdJmZNP2YERkif94yio9MZ7Jpump`, a trending pump.fun token with a 1-day-old pool. Backup if it has dropped off or looks calm: any very new pool from trending_pools (re-run the check below).

## Setup before you hit record (not on camera)

```bash
cd ~/bounties/longtail-agent
export $(grep -E '^(COINGECKO_API_KEY|COINGECKO_API_PLAN|SOLANA_RPC_URL)=' ~/.env | xargs)   # do this OFF camera, then clear
clear
.venv/bin/uvicorn receipts.app:app &      # web page at http://127.0.0.1:8000, then clear again
```
Pre-run both tokens once so you know the output. Never run `env`, `cat ~/.env` or `history` on camera.

## Shot list

| Time | On screen | Say |
|---|---|---|
| 0:00-0:15 | Title card or the README top: "Receipts: every number has a receipt" | "Long-tail Solana tokens are where most people get hurt: thin liquidity, brand-new pools, concentrated holders. Token reports and AI summaries often just assert numbers. Receipts is a due-diligence agent where every number has a receipt: the source, the endpoint, the time, and the raw response." |
| 0:15-0:55 | Terminal, big font. Type and run: `.venv/bin/python -m receipts EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm --md`. Scroll to the score line, then the Checks list. | "I give it a Solana mint address. This one is dogwifhat. It pulls from the CoinGecko API and Solana RPC, runs eight risk checks, and prints a score: 88 out of 100, eight of eight checks assessed. Mint authority renounced, no freeze authority, pool is over a thousand days old. It warns on top-10 holder concentration and on liquidity against fully diluted value. Each line ends with the receipt keys it used." |
| 0:55-1:35 | Scroll to the evidence table, or switch to the web page and open the same mint, then expand evidence (or run `--json`). Highlight three rows: `holders.top10_share_pct`, `pool.age_days`, `mint.authority`. | "Now the proof. This table is the only place numbers come from. Top-10 holders: 45.29 percent, from Solana RPC getTokenLargestAccounts, with the fetch time and the raw response, the actual token accounts and their amounts. Pool age: 1108 days, from CoinGecko's onchain pools endpoint; the raw excerpt shows pool_created_at, November 2023. Mint authority: none, straight from getAccountInfo. If a source fails, the check says unknown and is left out of the score. Nothing is invented." |
| 1:35-2:05 | Run `.venv/bin/python -m receipts As3rxG4S3zAfWiKfxdJmZNP2YERkif94yio9MZ7Jpump --md`. Show the score line and the two FAIL lines. | "Now a risky one, picked from CoinGecko's trending pools: Jellykit. Score 69. The pool is one day old: fail. And 24 hour volume is about 60 times the liquidity of its pools: fail, a classic wash-trading or pump pattern. Price on CoinGecko also differs from the pool price by 3.7 percent. Open the receipts: the volume and liquidity sums are right there in the raw CoinGecko response." |
| 2:05-2:30 | Split screen: README tables "How we use the CoinGecko API" and "How we use Solana". | "CoinGecko is the core: coins by contract for price and FDV, onchain tokens for total liquidity, onchain pools for volume, pool price and pool age. Four of the eight checks depend on it. Solana RPC gives the mint and freeze authority, Token-2022 extensions like permanent delegate and transfer fees, and the top-10 holder share, with program-owned accounts detected by an ed25519 curve test." |
| 2:30-2:45 | Repo URL on screen, or README "Try it in 60 seconds" | "Receipts is open source, runs from the command line or a web page, and has tests with no network. Clone it, add a CoinGecko key, and check any token in a minute. Every number has a receipt. Thanks." |

## Real output to expect (2026-12-03 runs)

Live run, WIF, `--md`:
```
Score: 88/100 (8 of 8 checks assessed; unavailable data is not scored) (generated 2026-12-03T07:58:55Z)

dogwifhat (WIF): price $0.133547, market cap $133,403,635.00, FDV $133,403,635.00, total liquidity $2,587,786.33. Warnings: Top-10 holder concentration, Liquidity / FDV. Passed: Mint authority renounced, No freeze authority, Token-2022 extensions, 24h DEX volume / DEX liquidity, CoinGecko price vs pool price, Pool age.

- **WARN** Top-10 holder concentration: Top 10 token accounts (incl. pools/exchanges/vesting) hold 45.3% of supply; 43.9% excluding 1 program-owned (PDA) accounts. Status uses the full figure. Receipts: `holders.top10_share_pct`, `holders.top10_share_excl_programs_pct`
- **WARN** Liquidity / FDV: Liquidity is 1.94% of FDV (total across pools, $2,587,786). Receipts: `onchain.liquidity_usd_total`, `coingecko.fdv_usd`
- **PASS** Pool age: Top pool is 1108 days old. Receipts: `pool.age_days`
```

Receipts to open (from `--json`, fields `endpoint`, `fetched_at`, `raw_excerpt`):
```
holders.top10_share_pct   45.2905  getTokenLargestAccounts  2026-12-03T07:58:14Z
  raw_excerpt: [{"address":"9HSgJUDbGigu6Qj1ya1yuwGqg8CAatEMra8sWwDRA7rH","amount":"175887378238713"},{"address":"7XX64f8UKE1nxNCSwncCUj3c2FJYdXHmDV5xd5DRdFky","amount":"109101533702538"},...
pool.age_days             1108  /onchain/networks/solana/tokens/EKpQ.../pools  2026-12-03T07:58:12Z
  raw_excerpt: {"pool_created_at":"2023-11-20T20:10:04Z","fetched_at":"2026-12-03T07:58:12Z"}
mint.authority            None  getAccountInfo  2026-12-03T07:58:12Z
  raw_excerpt: {"mintAuthority":null}
```

Risky token, Jellykit, `--md`:
```
Score: 69/100 (8 of 8 checks assessed; unavailable data is not scored)
Jellykit (JELLYKIT): price $0.00028125, market cap $270,712.00, FDV $270,712.00, total liquidity $35,857.92. Failed checks: 24h DEX volume / DEX liquidity, Pool age. Warnings: CoinGecko price vs pool price. ...
- **FAIL** 24h DEX volume / DEX liquidity: 24h on-chain volume is 60.40x the liquidity of the same 20 pools (very high turnover can mean wash trading). Receipts: `pool.volume_24h_usd_sum`, `pool.liquidity_usd_sum`
- **WARN** CoinGecko price vs pool price: Prices differ by 3.71%. Receipts: `coingecko.price_usd`, `pool.price_usd`
- **FAIL** Pool age: Top pool is 1 days old. Receipts: `pool.age_days`
```
Raw receipt for the volume check: `pool.volume_24h_usd_sum` 7871947.65 and `pool.liquidity_usd_sum` 130330.48, each with the CoinGecko `/onchain/networks/solana/tokens/<mint>/pools` endpoint and a `raw_excerpt` listing the per-pool values (`reserve_in_usd`, `volume_usd.h24`). Do not quote the 60x from memory; read it from the screen.

Other candidates seen the same day: WEIRDCORE (`5Bca3oUBDCawrf5WCShW25d2jLJ6hVLXXTn9kpLspump`, score 62, FAIL pool age and volume 13.8x liquidity, WARN top-10 holders 35.9%); TERMINUS (`6aPXErchjfESVWejxNu4JWM4xdzCMSwooXtgZDrR4rtR`, score 64, WARN Token-2022 `transferFeeConfig`, pool age 0 days).

Known honest gap (say it if it happens): on the RPC used for testing, Jupiter (JUP) and BONK returned "account index service overloaded" for `getTokenLargestAccounts`, so the top-10 check showed UNKNOWN and "7 of 8 checks assessed". That is the design working (unknown, not scored), but pick WIF for the main run so all 8 are assessed.

## Recording checklist

- Cmd+Shift+5, choose "Record Selected Portion" or entire screen, Options: microphone on, save to Desktop. Stop from the menu bar icon.
- Terminal font 18-20 pt, dark theme with high contrast, window about 100 columns. Browser zoom 125%.
- Close all other apps and browser tabs; turn on Do Not Disturb so no notifications pop up.
- Hide `~/.env`: do not open it, no editor tabs for it. Export the env in a setup step before recording, then `clear`.
- Do not run `env`, `printenv`, `echo $COINGECKO_API_KEY`, or `history`. Disable terminal history display (`unset HISTFILE` before starting). Never show the key, the RPC URL (it can contain a provider token), or your dashboard pages.
- Rehearse once and time it; target 2:45, hard stop at 3:00. Keep the cursor still and zoom into receipts rows.
- Re-run the two commands right before recording so the numbers on screen are today's. Do not edit numbers in post. Fabricated results disqualify.
- After recording, kill the server (`kill %1` or `pkill -f "uvicorn receipts.app"`).
