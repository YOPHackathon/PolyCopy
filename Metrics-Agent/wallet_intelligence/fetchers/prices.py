"""
Fetch price history from the Polymarket CLOB API.
Endpoint: GET clob.polymarket.com/prices-history?market={token_id}&interval={interval}&fidelity={fidelity}

Response format: {"history": [{"t": unix_timestamp, "p": price_float}, ...]}
NOTE: This is NOT OHLC data — just timestamp + price snapshots.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import aiohttp

from wallet_intelligence.config import CLOB_BASE, DATA_API_BASE, CACHE_TTL_PRICES
from wallet_intelligence.utils.cache import MongoCache

logger = logging.getLogger(__name__)


async def fetch_price_at_time(
    token_id: str,
    target_ts: int,
    session: aiohttp.ClientSession,
    cache: MongoCache,
    condition_id: str | None = None,
) -> float | None:
    """
    Find the price of a token closest to a target Unix timestamp.
    Tries CLOB prices-history first, falls back to Data API trades if condition_id is provided.
    Returns the price (float) or None if unavailable.
    """
    history = await _fetch_price_history(token_id, session, cache)
    if history:
        return _find_closest_price(history, target_ts)

    # Fallback to Data API if no CLOB history and we have a condition_id
    if condition_id:
        return await _fetch_price_from_data_api(condition_id, token_id, target_ts, session)

    return None


async def fetch_price_series(
    token_id: str,
    session: aiohttp.ClientSession,
    cache: MongoCache,
) -> list[dict]:
    """
    Fetch the full price history for a token.
    Returns list of {"t": timestamp, "p": price} dicts.
    Used for historical analysis at multiple price points.
    """
    return await _fetch_price_history(token_id, session, cache)


async def _fetch_price_history(
    token_id: str,
    session: aiohttp.ClientSession,
    cache: MongoCache,
) -> list[dict]:
    """
    Fetch price history data for a token_id.
    Tries multiple intervals to get the most granular data available.
    Caches the result.
    """
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cache_key = f"prices_{token_id}_{date_str}"

    cached = await cache.get("prices_cache", cache_key)
    if cached is not None:
        return cached

    # Try to get max history with fine granularity
    # interval=max gets all available data, fidelity=1 gets 1-hour candles
    # Try multiple intervals and fidelities to get the best data available
    # fidelity: 1=1m, 60=1h
    intervals_to_try = [
        ("max", 1),
        ("max", 60),
        ("1m", 1),
        ("1m", 60),
        ("1w", 1),
        ("1d", 1),
    ]

    history: list[dict] = []

    for interval, fidelity in intervals_to_try:
        url = f"{CLOB_BASE}/prices-history"
        params = {
            "market": token_id,
            "interval": interval,
            "fidelity": fidelity,
        }

        try:
            async with session.get(url, params=params) as resp:
                if resp.status != 200:
                    status_text = await resp.text()
                    logger.debug(f"Price history API error {resp.status} for {token_id} ({interval}): {status_text}")
                    continue

                data = await resp.json()
                h = data.get("history", [])
                if h:
                    history = h
                    break

        except Exception as e:
            logger.debug(f"Price history exception for {token_id} ({interval}): {e}")
            continue

    if history:
        await cache.set("prices_cache", cache_key, history, CACHE_TTL_PRICES)
        logger.debug(f"Cached {len(history)} price points for {token_id}")
    else:
        logger.info(f"No price history available for {token_id} (likely AMM-only or archived market)")

    return history


def _find_closest_price(history: list[dict], target_ts: int) -> float | None:
    """
    Find the price data point closest to the target timestamp.
    Returns the price value.
    """
    if not history:
        return None

    closest = min(history, key=lambda p: abs(p["t"] - target_ts))

    # Log the time delta for data quality awareness
    delta_seconds = abs(closest["t"] - target_ts)
    if delta_seconds > 3600:  # More than 1 hour off
        logger.debug(
            f"Closest price point is {delta_seconds}s ({delta_seconds / 3600:.1f}h) "
            f"from target time"
        )

    return float(closest["p"])


def get_price_at_multiple_points(
    history: list[dict],
    timestamps: list[int],
) -> list[tuple[int, float | None]]:
    """
    Get prices at multiple timestamps from a pre-fetched history.
    Returns list of (timestamp, price) tuples.
    Useful for analyzing price evolution around a trade.
    """
    results = []
    for ts in timestamps:
        price = _find_closest_price(history, ts)
        results.append((ts, price))
    return results


async def _fetch_price_from_data_api(
    condition_id: str,
    asset_id: str,
    target_ts: int,
    session: aiohttp.ClientSession,
) -> float | None:
    """
    Fallback: fetch global trades from Data API to find a price around target_ts.
    Used for non-CLOB (AMM) markets where prices-history is unavailable.
    """
    url = f"{DATA_API_BASE}/trades"
    params = {
        "market": condition_id,
        "limit": 100,
    }

    try:
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                return None
            trades = await resp.json()

        if not trades:
            return None

        # Filter for the specific outcome (asset_id)
        asset_trades = [t for t in trades if t.get("asset") == asset_id]
        if not asset_trades:
            return None

        # Find trade closest to target_ts
        closest = min(asset_trades, key=lambda t: abs(int(t["timestamp"]) - target_ts))
        
        delta = abs(int(closest["timestamp"]) - target_ts)
        if delta > 3600:
            logger.debug(f"Data API fallback price is {delta}s off")

        return float(closest["price"])

    except Exception as e:
        logger.debug(f"Data API price fallback error: {e}")
        return None
