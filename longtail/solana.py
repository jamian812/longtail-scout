"""Solana mainnet RPC checks (public endpoint, read-only, no wallet, no signing).

Used to verify a mint on-chain and read the two authorities that matter most
for long-tail token risk:
  - mintAuthority   : if set, new supply can still be minted at any time
  - freezeAuthority : if set, holder accounts can be frozen by the authority
"""
import json
import os
import urllib.request

RPC = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")


def _rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read().decode())
    if "error" in out:
        raise RuntimeError(f"Solana RPC error: {out['error']}")
    return out.get("result")


def mint_info(mint_address):
    """Return dict with exists/decimals/supply/mint_authority/freeze_authority, or None."""
    res = _rpc("getAccountInfo", [mint_address, {"encoding": "jsonParsed"}])
    value = (res or {}).get("value")
    if not value:
        return None
    parsed = (value.get("data") or {}).get("parsed") or {}
    if parsed.get("type") != "mint":
        return {"exists": True, "is_mint": False, "owner": value.get("owner")}
    info = parsed.get("info") or {}
    return {
        "exists": True,
        "is_mint": True,
        "decimals": info.get("decimals"),
        "supply_raw": info.get("supply"),
        "mint_authority": info.get("mintAuthority"),
        "freeze_authority": info.get("freezeAuthority"),
        "owner_program": value.get("owner"),
        "slot": (res or {}).get("context", {}).get("slot"),
    }
