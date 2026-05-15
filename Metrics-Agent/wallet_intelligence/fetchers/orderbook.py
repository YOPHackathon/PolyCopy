"""
Fetch live orderbook data from the Polymarket CLOB API.
Endpoint: GET clob.polymarket.com/book?token_id={token_id}

Response: {bids: [{price, size}], asks: [{price, size}], last_trade_price, ...}
No caching — always live data.
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from wallet_intelligence.config import CLOB_BASE

logger = logging.getLogger(__name__)


async def fetch_orderbook(
    token_id: str,
    session: aiohttp.ClientSession,
) -> dict[str, Any] | None:
    """
    Fetch the live orderbook for a token.
    Returns computed orderbook metrics or None on failure.
    No caching — live data only.
    """
    url = f"{CLOB_BASE}/book"
    params = {"token_id": token_id}

    try:
        async with session.get(url, params=params) as resp:

            data = await resp.json()

    except Exception as e:
        logger.error(f"Error fetching orderbook for {token_id}: {e}")
        return None

    return _compute_orderbook_metrics(data)


def _compute_orderbook_metrics(data: dict) -> dict[str, Any]:
    """
    Compute derived metrics from raw orderbook data.
    """
    bids = data.get("bids", [])
    asks = data.get("asks", [])

    # Parse and sort
    parsed_bids = [
        {"price": float(b["price"]), "size": float(b["size"])}
        for b in bids
        if b.get("price") and b.get("size")
    ]
    parsed_asks = [
        {"price": float(a["price"]), "size": float(a["size"])}
        for a in asks
        if a.get("price") and a.get("size")
    ]

    # Sort bids descending (highest first), asks ascending (lowest first)
    parsed_bids.sort(key=lambda x: x["price"], reverse=True)
    parsed_asks.sort(key=lambda x: x["price"])

    best_bid = parsed_bids[0]["price"] if parsed_bids else 0.0
    best_ask = parsed_asks[0]["price"] if parsed_asks else 1.0

    spread = best_ask - best_bid
    mid_price = (best_bid + best_ask) / 2 if (best_bid and best_ask) else 0.0

    # Depth: sum of USD value available in top 10 levels
    bid_depth_usd = sum(b["price"] * b["size"] for b in parsed_bids[:10])
    ask_depth_usd = sum(a["price"] * a["size"] for a in parsed_asks[:10])

    # Total depth on both sides
    total_bid_depth = sum(b["price"] * b["size"] for b in parsed_bids)
    total_ask_depth = sum(a["price"] * a["size"] for a in parsed_asks)

    last_trade_price = None
    if data.get("last_trade_price"):
        try:
            last_trade_price = float(data["last_trade_price"])
        except (ValueError, TypeError):
            pass

    return {
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread": spread,
        "mid_price": mid_price,
        "bid_depth_usd": bid_depth_usd,
        "ask_depth_usd": ask_depth_usd,
        "total_bid_depth_usd": total_bid_depth,
        "total_ask_depth_usd": total_ask_depth,
        "n_bid_levels": len(parsed_bids),
        "n_ask_levels": len(parsed_asks),
        "last_trade_price": last_trade_price,
    }
