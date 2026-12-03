# Submission answers (Superteam Earn form)

Track: AI Agents. Paste each answer as written. Word limits are from the form.

## Project name
Receipts

## One-line pitch (max 120 characters)
Solana token due-diligence agent: 8 risk checks, every number backed by a CoinGecko or Solana RPC receipt.

## What role does Coingecko API play in your project? (max 150 words)
CoinGecko is the source for the market side of every report. Endpoints and fields:
- `/coins/solana/contract/{mint}`: `id`, `name`, `symbol`, `market_data.current_price.usd`, `market_cap.usd`, `fully_diluted_valuation.usd`, `total_volume.usd`.
- `/onchain/networks/solana/tokens/{mint}`: `price_usd`, `fdv_usd`, `total_reserve_in_usd`.
- `/onchain/networks/solana/tokens/{mint}/pools` (page 1, up to 20 pools): `reserve_in_usd`, `volume_usd.h24`, `pool_created_at`, `base/quote_token_price_usd`, pool name.
- `/coins/{id}`: `platforms.solana`, to resolve a coin id to a mint.

They drive four checks: liquidity vs FDV, 24h DEX volume vs DEX liquidity, CoinGecko price vs pool price, and pool age. Each value is stored with its endpoint, parameters, fetch time and raw response excerpt, so the agent's answers are grounded in data. If an endpoint fails, the check shows `unknown` and is left out of the score.

## How does your project use Solana? (max 120 words)
Receipts reads Solana through JSON-RPC (`SOLANA_RPC_URL`, public mainnet-beta by default):
- `getAccountInfo` (jsonParsed) on the mint: program (`spl-token` or `spl-token-2022`), `mintAuthority`, `freezeAuthority`, `supply`, `decimals`, Token-2022 `extensions` (`permanentDelegate`, `transferFeeConfig`, and others).
- `getTokenLargestAccounts`: top-10 token account balances, giving top-10 share of supply.
- `getMultipleAccounts` (jsonParsed): owner of those accounts. Owners off the ed25519 curve (PDAs: pools, vaults, vesting programs) are tested in pure Python and excluded from a second concentration figure.

These feed four checks: mint authority, freeze authority, risky Token-2022 extensions and top-10 concentration. Read-only; it never signs or sends a transaction.

## Any feedback on building with Coingecko API? (max 80 words)
- Pro and demo plans use different base URLs and header names (`x-cg-pro-api-key` vs `x-cg-demo-api-key`); we made the plan a setting.
- Keyless, the `/onchain/...` endpoints returned HTTP 401 in our run, so those checks degrade to `unknown`.
- The pool endpoint docs describe `reserve_in_usd` only as "Total reserve in USD"; the token endpoint's note that `total_reserve_in_usd` counts only the requested token explained why it differs from our pool sum. Stating this on the pool page would help.

## Links
- GitHub: https://github.com/PrajwalSaggurthi/receipts-solana
- Demo video: <video link>
- X handle: <X handle>
