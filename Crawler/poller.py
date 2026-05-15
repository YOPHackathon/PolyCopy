import requests
from config import POLYMARKET_TRADES_URL


def poll_polly(last_timestamp=None):
    """Fetch recent trades from Polymarket and extract unique wallets.

    Args:
        last_timestamp: Unix timestamp to fetch trades after. None = fetch latest.

    Returns:
        tuple: (wallets, max_timestamp)
            - wallets: list of trade dicts, deduplicated by proxyWallet
            - max_timestamp: highest timestamp in the batch (for next poll cursor)
    """
    params = {"limit": 100}
    if last_timestamp is not None:
        params["after"] = last_timestamp

    response = requests.get(POLYMARKET_TRADES_URL, params=params)
    response.raise_for_status()
    trades = response.json()

    if not trades:
        return [], last_timestamp

    # Deduplicate by proxyWallet — keep first occurrence (most recent trade context)
    seen = set()
    wallets = []
    for trade in trades:
        addr = trade["proxyWallet"]
        if addr not in seen:
            seen.add(addr)
            wallets.append(trade)

    max_ts = max(t["timestamp"] for t in trades)
    return seen, max_ts
