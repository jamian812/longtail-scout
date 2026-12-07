# Test results — 7 Dec 2026, ~23:23–23:24 WIB (16:23–16:24 UTC), live public endpoints

## Unit tests (offline)
`python3 -m unittest discover -s tests` → **5/5 OK**
(healthy pool scores ≥65 · thin+parabolic pool flagged · live mint authority is a
hard flag · renounced authorities clean · missing mint flagged)

## End-to-end live runs (no API key)

| Command | Result |
|---|---|
| `python3 -m longtail scout --pages 2 --out examples --html` | ✅ 33 new Solana pools screened → **1 survivor, 32 rejected**; top-3 enriched with Solana RPC authority checks. Output: `examples/brief_scout.md/.json/.html` |
| `python3 -m longtail check EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v --out examples` | ✅ USDC memo: price $1.0001, FDV $8.69B, total liquidity $303.2M, best pool 97/100, mint+freeze authority **live (disclosed)**, verdict WATCHLIST. Output: `examples/check_EPjFWdd5Aufq.*` |
| `python3 -m longtail check bonk --out examples` | ✅ BONK via CoinGecko id: price, mcap $171.1M, 24h vol $23.2M, +1.97% 24h. Output: `examples/check_bonk.*` |
| `python3 -m longtail movers --out examples --html` | ✅ Universe **167** Solana-ecosystem coins ($100K–$100M); top gainer BLESS +28.3%, top loser JELLYJELLY −12.5%. Output: `examples/brief_movers.*` |

## Bugs found & fixed during testing
1. CLI flags after the subcommand were rejected → flags now accepted per-subcommand.
2. Scout let critically-thin pools pass as SPECULATIVE → hard gates now force AVOID,
   including after on-chain enrichment (survivors 22 → 1 on the same live data).
3. `check` auto-rejected USDC for its (by-design) live authorities → flags are now
   disclosed-not-fatal when liquidity is deep and the best pool scores ≥ 65; they
   remain a hard AVOID for thin long-tail tokens.
4. `movers` returned an empty universe (ascending market-cap order is all dead
   zero-caps on the public tier) → switched to descending order, 250/page, $100K floor.

## Not tested / not done (by instruction)
- No submission to Superteam, no X post, no payment, no API-key claim.
- No GitHub repo creation (needs the user's account/decision).
