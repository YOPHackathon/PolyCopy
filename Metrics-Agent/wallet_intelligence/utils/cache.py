"""
MongoDB cache layer for API responses.
Prevents hammering the Polymarket APIs during development.
"""

from __future__ import annotations

import time
import logging
from typing import Any, Callable, Awaitable

from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


class MongoCache:
    """
    Async MongoDB-backed cache for API responses.
    Each collection represents a different type of cached data.
    Documents have: {_id: cache_key, data: ..., cached_at: ..., ttl: ...}
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def get(self, collection: str, key: str) -> dict | None:
        """Retrieve a cached value. Returns None if not found, expired, or on error."""
        try:
            doc = await self.db[collection].find_one({"_id": key})
            if doc is None:
                return None

            # Check TTL
            ttl = doc.get("ttl")
            if ttl is not None:
                cached_at = doc.get("cached_at", 0)
                if time.time() - cached_at > ttl:
                    logger.debug(f"Cache expired: {collection}/{key}")
                    await self.db[collection].delete_one({"_id": key})
                    return None

            logger.debug(f"Cache hit: {collection}/{key}")
            return doc.get("data")
        except Exception:
            return None

    async def set(
        self, collection: str, key: str, value: Any, ttl_seconds: int | None = None
    ) -> None:
        """Store a value in cache. TTL=None means no expiration. Fails silently."""
        try:
            doc = {
                "_id": key,
                "data": value,
                "cached_at": time.time(),
                "ttl": ttl_seconds,
            }
            await self.db[collection].replace_one(
                {"_id": key}, doc, upsert=True
            )
            logger.debug(f"Cache set: {collection}/{key}")
        except Exception:
            pass  # Cache write failure is non-critical

    async def get_or_fetch(
        self,
        collection: str,
        key: str,
        fetch_fn: Callable[[], Awaitable[Any]],
        ttl_seconds: int | None = None,
    ) -> Any:
        """
        Cache-through helper: returns cached value if available,
        otherwise calls fetch_fn, caches the result, and returns it.
        """
        cached = await self.get(collection, key)
        if cached is not None:
            return cached

        logger.debug(f"Cache miss: {collection}/{key} — fetching...")
        result = await fetch_fn()
        await self.set(collection, key, result, ttl_seconds)
        return result

    async def clear_collection(self, collection: str) -> int:
        """Clear all entries in a cache collection. Returns count deleted."""
        result = await self.db[collection].delete_many({})
        return result.deleted_count
