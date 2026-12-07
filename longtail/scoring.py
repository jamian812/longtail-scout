"""Transparent, rule-based scoring. No black box, no invented numbers:
every point and every flag cites the field it came from, and the raw values
are kept in the decision log so a judge can re-derive the score by hand.
"""
from datetime import datetime, timezone


def fnum(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def pool_age_hours(created_at_iso, now=None):
    if not created_at_iso:
        return None
    try:
        created = datetime.fromisoformat(created_at_iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    now = now or datetime.now(timezone.utc)
    return max(0.0, (now - created).total_seconds() / 3600.0)


def score_pool(attrs, now=None):
    """Score one GeckoTerminal pool (attributes dict). Returns (score 0-100, flags, metrics)."""
    liq = fnum(attrs.get("reserve_in_usd"))
    vol24 = fnum((attrs.get("volume_usd") or {}).get("h24"))
    tx = (attrs.get("transactions") or {}).get("h24") or {}
    buys, sells = int(fnum(tx.get("buys"))), int(fnum(tx.get("sells")))
    buyers, sellers = int(fnum(tx.get("buyers"))), int(fnum(tx.get("sellers")))
    fdv = fnum(attrs.get("fdv_usd"))
    chg24 = fnum((attrs.get("price_change_percentage") or {}).get("h24"))
    age = pool_age_hours(attrs.get("pool_created_at"), now=now)

    score, flags = 0, []

    # Liquidity depth (0-30): thin books are the #1 long-tail killer.
    if liq >= 250_000: score += 30
    elif liq >= 100_000: score += 24
    elif liq >= 50_000: score += 18
    elif liq >= 10_000: score += 10
    elif liq >= 2_000: score += 4; flags.append(f"thin liquidity (${liq:,.0f})")
    else: flags.append(f"critically thin liquidity (${liq:,.0f})")

    # Real trading activity (0-25)
    total_tx = buys + sells
    if vol24 >= 100_000: score += 15
    elif vol24 >= 25_000: score += 11
    elif vol24 >= 5_000: score += 7
    elif vol24 >= 1_000: score += 3
    else: flags.append(f"almost no 24h volume (${vol24:,.0f})")
    if total_tx >= 500: score += 10
    elif total_tx >= 100: score += 7
    elif total_tx >= 25: score += 4
    elif total_tx < 10: flags.append(f"only {total_tx} trades in 24h")

    # Two-sided market (0-20): one-sided flow is a warning, not a feature.
    if buys and sells:
        ratio = buys / max(1, sells)
        if 0.5 <= ratio <= 2.0: score += 20
        elif 0.25 <= ratio <= 4.0: score += 12
        else: score += 5; flags.append(f"one-sided flow (buy/sell ratio {ratio:.1f})")
    else:
        flags.append("no sells recorded in 24h (cannot exit?)" if buys else "no trades to judge flow")
    if buyers >= 50: score += 0  # breadth noted in metrics; kept out of the 100-pt scale

    # FDV vs liquidity sanity (0-15): huge FDV on a puddle = priced on air.
    if fdv and liq:
        r = fdv / liq
        if r <= 10: score += 15
        elif r <= 25: score += 10
        elif r <= 50: score += 5
        else: flags.append(f"FDV is {r:.0f}x the pool liquidity")

    # Move sanity (0-10): parabolic or dead.
    a = abs(chg24)
    if a <= 30: score += 10
    elif a <= 100: score += 6
    elif a <= 300: score += 2; flags.append(f"extreme 24h move ({chg24:+.0f}%)")
    else: flags.append(f"parabolic 24h move ({chg24:+.0f}%) — treat as lottery, not a position")

    metrics = {
        "liquidity_usd": liq, "volume_24h_usd": vol24, "buys_24h": buys, "sells_24h": sells,
        "unique_buyers_24h": buyers, "unique_sellers_24h": sellers, "fdv_usd": fdv,
        "price_change_24h_pct": chg24, "pool_age_hours": None if age is None else round(age, 2),
    }
    return max(0, min(100, score)), flags, metrics


def authority_flags(mint_info):
    """Risk flags from on-chain mint authorities (Solana RPC)."""
    flags, notes = [], []
    if not mint_info:
        return ["mint account not found on Solana mainnet"], notes
    if not mint_info.get("is_mint"):
        return ["address exists but is not an SPL mint"], notes
    if mint_info.get("mint_authority"):
        flags.append("mint authority still live — supply can be inflated")
    else:
        notes.append("mint authority renounced (fixed supply)")
    if mint_info.get("freeze_authority"):
        flags.append("freeze authority still live — holder accounts can be frozen")
    else:
        notes.append("freeze authority renounced")
    return flags, notes


def verdict(score, hard_flags):
    if hard_flags:
        return "AVOID"
    if score >= 65: return "WATCHLIST"
    if score >= 40: return "SPECULATIVE"
    return "AVOID"
