"""
Fetch market metadata from the Polymarket Gamma API.
Endpoint: GET gamma-api.polymarket.com/markets?condition_id={id}
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from wallet_intelligence.config import (
    GAMMA_BASE,
    FETCH_CONCURRENCY,
    CACHE_TTL_MARKETS,
)
from wallet_intelligence.models.report import MarketRecord
from wallet_intelligence.utils.cache import MongoCache

logger = logging.getLogger(__name__)


async def fetch_markets(
    condition_ids: list[str],
    session: aiohttp.ClientSession,
    cache: MongoCache,
) -> dict[str, MarketRecord]:
    """
    Fetch market metadata for a list of condition IDs.
    Checks cache first; fetches uncached markets concurrently.
    Returns dict[condition_id -> MarketRecord].
    """
    result: dict[str, MarketRecord] = {}
    to_fetch: list[str] = []

    # Check cache for each
    for cid in set(condition_ids):
        cached = await cache.get("markets_cache", f"market_{cid}")
        if cached is not None:
            try:
                result[cid] = MarketRecord.from_api(cached)
            except Exception as e:
                logger.warning(f"Failed to parse cached market {cid}: {e}")
                to_fetch.append(cid)
        else:
            to_fetch.append(cid)

    if not to_fetch:
        logger.info(f"All {len(result)} markets from cache")
        return result

    logger.info(f"Fetching {len(to_fetch)} uncached markets ({len(result)} from cache)")

    # Fetch with concurrency limit
    semaphore = asyncio.Semaphore(FETCH_CONCURRENCY)

    async def _fetch_one(cid: str) -> tuple[str, dict | None]:
        async with semaphore:
            return await _fetch_market(cid, session)

    tasks = [_fetch_one(cid) for cid in to_fetch]
    fetched = await asyncio.gather(*tasks, return_exceptions=True)

    for item in fetched:
        if isinstance(item, Exception):
            logger.error(f"Market fetch error: {item}")
            continue

        cid, raw = item
        if raw is None:
            continue

        try:
            market = MarketRecord.from_api(raw)
            result[cid] = market

            # Cache — resolved markets get longer TTL
            ttl = None if market.closed else CACHE_TTL_MARKETS
            await cache.set("markets_cache", f"market_{cid}", raw, ttl)
        except Exception as e:
            logger.error(f"Failed to parse market {cid}: {e}")

    logger.info(f"Total markets loaded: {len(result)}")
    return result


async def _fetch_market(
    condition_id: str,
    session: aiohttp.ClientSession,
) -> tuple[str, dict | None]:
    """
    Fetch a single market by condition_id.
    Uses query param: GET /markets?condition_id={id}
    Returns the first matching market or None.
    """
    url = f"{GAMMA_BASE}/markets"
    params = {"condition_id": condition_id}

    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if not data:
                        logger.warning(f"No market found for {condition_id}")
                        return (condition_id, None)
                    for market in data:
                        if market.get("conditionId") == condition_id:
                            return (condition_id, market)
                    return (condition_id, data[0])

                if resp.status in [403, 429]:
                    wait = (attempt + 1) * 2
                    logger.debug(f"API blocked ({resp.status}) for {condition_id}. Retry {attempt+1} in {wait}s")
                    await asyncio.sleep(wait)
                    continue

                return (condition_id, None)
        except Exception as e:
            if attempt < max_retries - 1:
                await asyncio.sleep((attempt + 1) * 2)
            continue

    return (condition_id, None)
