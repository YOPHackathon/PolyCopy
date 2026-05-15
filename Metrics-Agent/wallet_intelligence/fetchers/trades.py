"""
Fetch trade history and positions from the Polymarket Data API.
Endpoint: GET data-api.polymarket.com/trades?user={wallet}
Endpoint: GET data-api.polymarket.com/positions?user={wallet}
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

import aiohttp

from wallet_intelligence.config import (
    DATA_API_BASE,
    API_PAGE_LIMIT,
    LOOKBACK_DAYS,
    CACHE_TTL_TRADES,
    CACHE_TTL_POSITIONS,
    MAX_TRADES_PER_WALLET,
    MAX_POSITIONS_PER_WALLET,
)
from wallet_intelligence.models.report import TradeRecord, PositionRecord
from wallet_intelligence.utils.cache import MongoCache

logger = logging.getLogger(__name__)


async def fetch_all_trades(
    wallet: str,
    session: aiohttp.ClientSession,
    cache: MongoCache,
) -> list[TradeRecord]:
    """
    Fetch all trades for a wallet from the Data API.
    Paginates until fewer than API_PAGE_LIMIT records are returned.
    Checks cache first; caches results for 24h.
    Filters out trades older than LOOKBACK_DAYS.
    """
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cache_key = f"trades_{wallet}_{today}"

    # Check cache
    cached = await cache.get("trades_cache", cache_key)
    if cached is not None:
        logger.info(f"Using cached trades for {wallet} ({len(cached)} records)")
        trades = [TradeRecord.from_api(t) for t in cached]
        return _filter_lookback(trades)

    # Fetch from API — paginate
    all_raw: list[dict] = []
    offset = 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    while len(all_raw) < MAX_TRADES_PER_WALLET:
        url = f"{DATA_API_BASE}/trades"
        params = {
            "user": wallet,
            "limit": API_PAGE_LIMIT,
            "offset": offset,
            "takerOnly": "false",
        }

        logger.info(f"Fetching trades offset={offset} for {wallet}")
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                text = await resp.text()
                logger.error(f"Trades API error {resp.status}: {text}")
                break
            page = await resp.json()

        if not page:
            break

        # Check if the oldest trade in this page is already older than our lookback
        # This assumes trades are returned newest first (reverse chronological)
        last_trade_ts = int(page[-1].get("timestamp", 0))
        last_trade_time = datetime.fromtimestamp(last_trade_ts, tz=timezone.utc)
        
        all_raw.extend(page)
        
        if last_trade_time < cutoff:
            logger.info(f"Reached lookback cutoff ({LOOKBACK_DAYS} days). Stopping fetch.")
            break

        if len(page) < API_PAGE_LIMIT:
            break

        offset += API_PAGE_LIMIT

    # Apply hard cap if needed
    if len(all_raw) > MAX_TRADES_PER_WALLET:
        logger.info(f"Hard cap reached ({MAX_TRADES_PER_WALLET}). Truncating trades.")
        all_raw = all_raw[:MAX_TRADES_PER_WALLET]

    # Cache raw data
    if all_raw:
        await cache.set("trades_cache", cache_key, all_raw, CACHE_TTL_TRADES)
        logger.info(f"Cached {len(all_raw)} trades for {wallet}")

    # Parse and filter
    trades = [TradeRecord.from_api(t) for t in all_raw]
    return _filter_lookback(trades)


async def fetch_all_positions(
    wallet: str,
    session: aiohttp.ClientSession,
    cache: MongoCache,
) -> list[PositionRecord]:
    """
    Fetch all current positions for a wallet from the Data API.
    """
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cache_key = f"positions_{wallet}_{today}"

    # Check cache
    cached = await cache.get("positions_cache", cache_key)
    if cached is not None:
        logger.info(f"Using cached positions for {wallet} ({len(cached)} records)")
        return [PositionRecord.from_api(p) for p in cached]

    # Fetch from API — paginate
    all_raw: list[dict] = []
    offset = 0

    while len(all_raw) < MAX_POSITIONS_PER_WALLET:
        url = f"{DATA_API_BASE}/positions"
        params = {
            "user": wallet,
            "limit": API_PAGE_LIMIT,
            "offset": offset,
        }

        logger.info(f"Fetching positions offset={offset} for {wallet}")
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                text = await resp.text()
                logger.error(f"Positions API error {resp.status}: {text}")
                break

            page = await resp.json()

        if not page:
            break

        all_raw.extend(page)

        if len(page) < API_PAGE_LIMIT:
            break

        offset += API_PAGE_LIMIT

    # Cache
    if all_raw:
        await cache.set("positions_cache", cache_key, all_raw, CACHE_TTL_POSITIONS)
        logger.info(f"Cached {len(all_raw)} positions for {wallet}")

    return [PositionRecord.from_api(p) for p in all_raw]


def _filter_lookback(trades: list[TradeRecord]) -> list[TradeRecord]:
    """Filter out trades older than LOOKBACK_DAYS."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)
    filtered = [t for t in trades if t.timestamp >= cutoff]
    if len(filtered) < len(trades):
        logger.info(
            f"Filtered {len(trades) - len(filtered)} trades older than {LOOKBACK_DAYS} days"
        )
    return filtered
