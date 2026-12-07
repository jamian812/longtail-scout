"""CoinGecko / GeckoTerminal client — public endpoints only, no API key required.

Data sources (all free tier, keyless):
  - CoinGecko REST   https://api.coingecko.com/api/v3/...
  - GeckoTerminal    https://api.geckoterminal.com/api/v2/...  (CoinGecko's onchain API)

If COINGECKO_API_KEY is set in the environment it is sent as a Demo key header,
which only raises rate limits; nothing in this project requires it.
"""
import json
import os
import time
import urllib.request
import urllib.error

CG = "https://api.coingecko.com/api/v3"
GT = "https://api.geckoterminal.com/api/v2"
UA = {"User-Agent": "longtail-scout/1.0 (hackathon build)", "Accept": "application/json"}


def _get(url, retries=3):
    headers = dict(UA)
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    if key and "api.coingecko.com" in url:
        headers["x-cg-demo-api-key"] = key
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429 and attempt < retries - 1:
                time.sleep(5 * (attempt + 1))  # public rate limit: back off, never hammer
                continue
            raise
    raise last


# ---------- CoinGecko (market data) ----------

def solana_ecosystem_markets(per_page=250):
    """Coins in the Solana Ecosystem category. Descending order + a wide page:
    ascending order is dominated by dead zero-cap listings on the public tier."""
    return _get(f"{CG}/coins/markets?vs_currency=usd&category=solana-ecosystem"
                f"&order=market_cap_desc&per_page={per_page}&page=1"
                f"&price_change_percentage=24h")


def trending_search():
    return _get(f"{CG}/search/trending")


def coin_by_id(coin_id):
    return _get(f"{CG}/coins/{coin_id}?localization=false&tickers=false"
                f"&market_data=true&community_data=false&developer_data=false")


def search(query):
    return _get(f"{CG}/search?query={urllib.parse.quote(query)}") if False else \
        _get(f"{CG}/search?query={query}")


# ---------- GeckoTerminal (Solana onchain data) ----------

def new_pools(page=1):
    return _get(f"{GT}/networks/solana/new_pools?page={page}")


def trending_pools(page=1):
    return _get(f"{GT}/networks/solana/trending_pools?page={page}")


def token_onchain(mint):
    return _get(f"{GT}/networks/solana/tokens/{mint}")


def token_pools(mint, page=1):
    return _get(f"{GT}/networks/solana/tokens/{mint}/pools?page={page}")


def pool(pool_address):
    return _get(f"{GT}/networks/solana/pools/{pool_address}")
