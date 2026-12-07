# 🦎 LongTail Scout — a due-diligence agent for Solana's long tail

**Track:** Superteam Earn × CoinGecko “Long Tail” hackathon — **AI Agents** track
(decided by the builder; this project is entered in this track only).
Listing: https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/
(built new, from scratch, during the hackathon window, 7 Dec 2026).
**Deadline:** 15 Dec 2026, 23:59 UTC.

Solana launches thousands of tokens a week; almost all of them are untradeable
within hours — thin books, one-sided flow, or a mint authority that can print
new supply over your position. **LongTail Scout is an agent that does the
boring, checkable work before anyone sizes a position:** it screens Solana's
newest pools, throws out the obvious risks *with its reasons written down*, and
writes a due-diligence memo for any single token — with every figure traceable
to the CoinGecko endpoint it came from.

It never trades and never touches a wallet. Its job is research, decisions and
a report a human can audit — exactly the “grounded agent” this track asks for.

## What it does

| Command | What the agent does |
|---|---|
| `scout` | Pulls Solana's newest pools (GeckoTerminal), scores each 0–100 on liquidity, real volume, trade count, two-sided flow, FDV-vs-liquidity and move sanity. Hard gates: critically thin liquidity (< $2K) or a parabolic 24h move (> +300%) = **AVOID**, whatever the score. The top survivors are then checked **on-chain via Solana RPC**: a live mint or freeze authority downgrades the verdict to AVOID for thin long-tail tokens. |
| `check <mint>` | One-token due-diligence memo: CoinGecko onchain price/FDV/volume/liquidity, its best pool's score, plus the mint's on-chain authorities from Solana mainnet RPC. |
| `check <coin-id>` | Same memo from CoinGecko market data for a listed coin (e.g. `bonk`). |
| `movers` | The long tail in one view: top 24h gainers/losers inside CoinGecko's Solana Ecosystem category, filtered to $100K–$100M market cap. |

Outputs: Markdown brief, a **JSON decision log** (raw metrics + a `source` URL
for every entry, so any number can be re-derived by hand), and an optional
standalone HTML demo page.

## Quick start (no API key, no dependencies — Python 3.10+ stdlib only)

```bash
git clone <this repo> && cd longtail-scout
python3 -m longtail scout  --out out --html     # screen new Solana pools
python3 -m longtail check EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v --out out
python3 -m longtail check bonk --out out
python3 -m longtail movers --out out --html
python3 -m unittest discover -s tests           # offline scoring tests
```

Real output from a live run on 7 Dec 2026 is committed in [`examples/`](examples/)
(regenerate it yourself with the commands above — numbers will differ, the
rules won't):

- `scout`: **33 new pools screened → 1 survivor, 32 rejected**, each rejection
  carrying its flag (thin liquidity, no volume, one-sided flow…).
- `check` on the USDC mint: best pool scored **97/100**; Solana RPC shows mint
  and freeze authority still live — disclosed in the memo (for USDC that is by
  design; for a thin memecoin the same flags are a hard AVOID).
- `movers`: universe of **167** Solana-ecosystem coins under $100M market cap.

## How CoinGecko API is used

CoinGecko data is the product's core — every score, flag and memo figure comes
from it, via the **public (keyless) endpoints**:

- GeckoTerminal (CoinGecko's onchain API): `/networks/solana/new_pools`,
  `/networks/solana/trending_pools`, `/networks/solana/tokens/{mint}`,
  `/networks/solana/tokens/{mint}/pools`, `/networks/solana/pools/{address}`
- CoinGecko REST: `/coins/markets?category=solana-ecosystem`,
  `/coins/{id}`, `/search/trending`, `/search`

An optional `COINGECKO_API_KEY` (Demo key, or the hackathon's complimentary
Analyst key) only raises rate limits — see [`.env.example`](.env.example).
No key is ever committed. Data is attributed to CoinGecko wherever it is shown,
per the CoinGecko attribution guide.

## How Solana is used

- **Solana onchain data** (via CoinGecko's onchain API, network `solana`):
  pools, tokens, liquidity, volume and trade flow are all Solana mainnet data.
- **Solana mainnet RPC** (public endpoint, read-only): `getAccountInfo` with
  `jsonParsed` reads each shortlisted mint's **mintAuthority** and
  **freezeAuthority** — the two on-chain facts that decide whether supply can
  be inflated or holders frozen. No wallet, no signing, no transactions.

## Scoring rules (fully transparent)

Liquidity 0–30 · volume + trade count 0–25 · two-sided flow 0–20 ·
FDV/liquidity sanity 0–15 · move sanity 0–10. Hard gates override the score:
critically thin liquidity, parabolic moves, a missing/non-mint address, and —
for thin tokens — a live mint or freeze authority. The full rule table lives in
[`longtail/scoring.py`](longtail/scoring.py) and is covered by unit tests.

## Screenshots

![Scout run](screenshots/01_scout.png)
![Due-diligence memo for the USDC mint](screenshots/02_check_usdc.png)

## Layout

```
longtail/   coingecko.py (API client) · solana.py (RPC) · scoring.py (rules)
            agent.py (scout/check/movers + rendering) · __main__.py (CLI)
tests/      offline unit tests for the scoring rules
examples/   real briefs + decision logs from a live run (7 Dec 2026)
```

## Notes & limits

- Public CoinGecko endpoints are rate-limited; the client backs off on HTTP 429
  instead of hammering. New-pool data is minutes old by nature — `scout` is a
  first filter, not a buy signal.
- Not financial advice. Scores are deterministic rules over CoinGecko data,
  published so anyone can disagree with them line by line.
