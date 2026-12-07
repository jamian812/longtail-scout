"""LongTail Scout agent: research -> decide -> report, on live CoinGecko data.

Modes:
  scout   Screen Solana's newest pools, score them, keep only the survivors.
  check   Due-diligence memo for one Solana mint (or CoinGecko coin id).
  movers  Biggest 24h movers inside the Solana Ecosystem category (the long tail end).
Every figure in the output carries the endpoint it came from (see `source` fields
in the JSON decision log). Data: CoinGecko / GeckoTerminal. Not financial advice.
"""
import html
import json
import re
from datetime import datetime, timezone

from . import coingecko as cg
from . import solana
from .scoring import score_pool, authority_flags, verdict, fnum

GT_POOL = "https://api.geckoterminal.com/api/v2/networks/solana/pools/"
GT_TOKEN = "https://api.geckoterminal.com/api/v2/networks/solana/tokens/"
MINT_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def _pool_entry(item):
    a = item.get("attributes") or {}
    rel = (item.get("relationships") or {})
    base = ((rel.get("base_token") or {}).get("data") or {}).get("id", "")
    mint = base.replace("solana_", "") if base.startswith("solana_") else None
    score, flags, metrics = score_pool(a)
    hard = [f for f in flags if "critically thin" in f or "parabolic" in f]
    return {
        "pool": a.get("name"), "pool_address": a.get("address"),
        "base_mint": mint, "score": score, "flags": flags, "metrics": metrics,
        "verdict": verdict(score, hard),
        "source": GT_POOL + str(a.get("address")),
    }


def scout(pages=2, min_score=40, enrich_top=3):
    """Screen new Solana pools. Enriches the top survivors with on-chain mint
    authority checks via Solana RPC (the check the listing itself suggests:
    drop pools whose mint authority is still live)."""
    entries, seen = [], set()
    for p in range(1, pages + 1):
        data = cg.new_pools(page=p)
        for item in data.get("data", []):
            addr = (item.get("attributes") or {}).get("address")
            if addr in seen:
                continue
            seen.add(addr)
            entries.append(_pool_entry(item))
    entries.sort(key=lambda e: e["score"], reverse=True)

    enriched = 0
    for e in entries:
        if enriched >= enrich_top:
            break
        if e["score"] < min_score or not e.get("base_mint"):
            continue
        try:
            info = solana.mint_info(e["base_mint"])
        except Exception as exc:  # RPC hiccup must not kill the run
            e["onchain_error"] = str(exc)
            continue
        hard, notes = authority_flags(info)
        e["onchain"] = {
            "mint_authority_live": bool(info and info.get("mint_authority")),
            "freeze_authority_live": bool(info and info.get("freeze_authority")),
            "decimals": info.get("decimals") if info else None,
            "notes": notes, "source": "solana mainnet RPC getAccountInfo (jsonParsed)",
        }
        e["flags"] = e["flags"] + hard
        hard_all = hard + [f for f in e["flags"] if "critically thin" in f or "parabolic" in f]
        e["verdict"] = verdict(e["score"], hard_all)
        enriched += 1

    survivors = [e for e in entries if e["score"] >= min_score and e["verdict"] != "AVOID"]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "scout", "pools_screened": len(entries),
        "survivors": survivors, "rejected_count": len(entries) - len(survivors),
        "top_scored": entries[:10],
        "attribution": "Data from CoinGecko API (GeckoTerminal onchain endpoints) + Solana mainnet RPC",
    }


def check(identifier):
    """Due diligence for one token: a Solana mint address, or a CoinGecko coin id."""
    out = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "mode": "check", "identifier": identifier}
    if MINT_RE.match(identifier or ""):
        tok = cg.token_onchain(identifier)
        attrs = (tok.get("data") or {}).get("attributes") or {}
        pools = cg.token_pools(identifier)
        pool_entries = [_pool_entry(i) for i in pools.get("data", [])]
        pool_entries.sort(key=lambda e: e["score"], reverse=True)
        try:
            info = solana.mint_info(identifier)
        except Exception as exc:
            info, out["onchain_error"] = None, str(exc)
        hard, notes = authority_flags(info)
        best = pool_entries[0] if pool_entries else None
        # Live authorities are a hard reject for thin long-tail tokens (the rug
        # vector this tool exists to catch). For an established token with deep
        # liquidity and a high-scoring best pool (e.g. USDC, whose issuer keeps
        # mint/freeze authority by design) the flags are disclosed, not fatal.
        deep = bool(best) and best["score"] >= 65 and fnum(attrs.get("total_reserve_in_usd")) >= 50_000
        hard_effective = [] if deep else hard
        if deep and hard:
            notes = notes + ["authority flags disclosed above; not auto-rejected because "
                             "liquidity is deep and the best pool scores >= 65"]
        out.update({
            "kind": "solana_mint", "name": attrs.get("name"), "symbol": attrs.get("symbol"),
            "price_usd": fnum(attrs.get("price_usd")), "fdv_usd": fnum(attrs.get("fdv_usd")),
            "volume_24h_usd": fnum((attrs.get("volume_usd") or {}).get("h24")),
            "total_liquidity_usd": fnum(attrs.get("total_reserve_in_usd")),
            "coingecko_coin_id": attrs.get("coingecko_coin_id"),
            "onchain": info, "authority_flags": hard, "authority_notes": notes,
            "best_pool": best,
            "verdict": verdict(best["score"] if best else 0, hard_effective),
            "sources": [GT_TOKEN + identifier, "solana mainnet RPC getAccountInfo (jsonParsed)"],
            "attribution": "Data from CoinGecko API (GeckoTerminal) + Solana mainnet RPC",
        })
    else:
        coin = cg.coin_by_id(identifier)
        md = coin.get("market_data") or {}
        out.update({
            "kind": "coingecko_id", "name": coin.get("name"), "symbol": (coin.get("symbol") or "").upper(),
            "price_usd": (md.get("current_price") or {}).get("usd"),
            "market_cap_usd": (md.get("market_cap") or {}).get("usd"),
            "volume_24h_usd": (md.get("total_volume") or {}).get("usd"),
            "change_24h_pct": md.get("price_change_percentage_24h"),
            "change_7d_pct": md.get("price_change_percentage_7d"),
            "ath_change_pct": md.get("ath_change_percentage", {}).get("usd") if isinstance(md.get("ath_change_percentage"), dict) else None,
            "solana_contract": ((coin.get("platforms") or {}).get("solana") or None),
            "sources": [f"https://api.coingecko.com/api/v3/coins/{identifier}"],
            "attribution": "Data from CoinGecko API",
        })
    return out


def movers(limit=10):
    markets = cg.solana_ecosystem_markets(per_page=250)
    rows = []
    for m in markets:
        mc = fnum(m.get("market_cap"))
        if mc < 100_000 or mc > 100_000_000:  # long tail: $100K-$100M, dead zero-caps excluded
            continue
        rows.append({
            "id": m.get("id"), "symbol": (m.get("symbol") or "").upper(), "name": m.get("name"),
            "price_usd": m.get("current_price"), "market_cap_usd": mc,
            "volume_24h_usd": m.get("total_volume"),
            "change_24h_pct": m.get("price_change_percentage_24h"),
            "source": f"https://api.coingecko.com/api/v3/coins/{m.get('id')}",
        })
    gainers = sorted(rows, key=lambda r: fnum(r["change_24h_pct"]), reverse=True)[:limit]
    losers = sorted(rows, key=lambda r: fnum(r["change_24h_pct"]))[:limit]
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "mode": "movers", "universe": len(rows), "gainers": gainers, "losers": losers,
            "attribution": "Data from CoinGecko API (/coins/markets, category=solana-ecosystem)"}


# ---------------- rendering ----------------

def _money(v):
    if v is None: return "n/a"
    v = float(v)
    if v >= 1_000_000: return f"${v/1e6:.2f}M"
    if v >= 1_000: return f"${v/1e3:.1f}K"
    return f"${v:,.2f}"


def to_markdown(result):
    lines = [f"# LongTail Scout — {result['mode']}", f"_{result['generated_at']} · {result.get('attribution','')}_", ""]
    if result["mode"] == "scout":
        lines.append(f"Screened **{result['pools_screened']}** new Solana pools · "
                     f"**{len(result['survivors'])} survivors** · {result['rejected_count']} rejected by the rules below.")
        lines.append("")
        for e in result["top_scored"]:
            m = e["metrics"]
            lines.append(f"## {e['pool']} — score {e['score']}/100 — {e['verdict']}")
            lines.append(f"- Liquidity {_money(m['liquidity_usd'])} · 24h volume {_money(m['volume_24h_usd'])} · "
                         f"buys/sells {m['buys_24h']}/{m['sells_24h']} · FDV {_money(m['fdv_usd'])} · 24h {m['price_change_24h_pct']:+.1f}% · pool age {m['pool_age_hours']}h")
            for fl in e["flags"]:
                lines.append(f"- ⚠️ {fl}")
            oc = e.get("onchain")
            if oc:
                lines.append(f"- On-chain (Solana RPC): mint authority {'LIVE' if oc['mint_authority_live'] else 'renounced'}, "
                             f"freeze authority {'LIVE' if oc['freeze_authority_live'] else 'renounced'}")
            lines.append(f"- Source: {e['source']}")
            lines.append("")
    elif result["mode"] == "check":
        lines.append(f"## {result.get('name')} ({result.get('symbol')}) — verdict: {result.get('verdict','see data')}")
        for k in ("price_usd", "fdv_usd", "market_cap_usd", "volume_24h_usd", "total_liquidity_usd", "change_24h_pct"):
            if k in result and result[k] is not None:
                lines.append(f"- {k}: {result[k]}")
        for fl in result.get("authority_flags", []):
            lines.append(f"- ⚠️ {fl}")
        for n in result.get("authority_notes", []):
            lines.append(f"- ✅ {n}")
        if result.get("best_pool"):
            bp = result["best_pool"]
            lines.append(f"- Best pool: {bp['pool']} (score {bp['score']}/100, liquidity {_money(bp['metrics']['liquidity_usd'])})")
        for s in result.get("sources", []):
            lines.append(f"- Source: {s}")
    elif result["mode"] == "movers":
        lines.append(f"Universe: {result['universe']} Solana-ecosystem coins with market cap < $100M.")
        lines.append("\n### Top gainers 24h")
        for r in result["gainers"]:
            lines.append(f"- {r['symbol']} {r['change_24h_pct']:+.1f}% · mcap {_money(r['market_cap_usd'])} · vol {_money(r['volume_24h_usd'])}")
        lines.append("\n### Top losers 24h")
        for r in result["losers"]:
            lines.append(f"- {r['symbol']} {r['change_24h_pct']:+.1f}% · mcap {_money(r['market_cap_usd'])} · vol {_money(r['volume_24h_usd'])}")
    lines.append("\n_Not financial advice. Scores are transparent rules over CoinGecko data, not predictions._")
    return "\n".join(lines) + "\n"


def to_html(result):
    md = html.escape(to_markdown(result))
    body = "\n".join(f"<p>{p}</p>" if not p.startswith("#") else f"<h2>{html.escape(p.lstrip('# '))}</h2>"
                     for p in md.split("\n") if p.strip())
    return ("<!doctype html><meta charset='utf-8'><title>LongTail Scout</title>"
            "<style>body{font-family:system-ui;max-width:820px;margin:2rem auto;padding:0 1rem;line-height:1.5}"
            "h1{font-size:1.4rem}h2{font-size:1.05rem;margin-top:1.4rem}</style>"
            f"<h1>🦎 LongTail Scout — Solana long-tail agent</h1>{body}"
            "<footer><small>Data from CoinGecko API · Solana mainnet RPC · Not financial advice</small></footer>")
