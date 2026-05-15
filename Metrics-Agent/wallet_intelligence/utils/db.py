"""
MongoDB persistence layer.
Saves all gathered data to the 'wallets' collection in the 'Hackathon' DB.
Each wallet document is identified by 'wallet_id' and contains:
  - report, trades, markets, positions, metrics — all in one document.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

# The single collection where wallets are stored
WALLETS_COLLECTION = "wallets"


class WalletDB:
    """
    Persists all intelligence data to the 'wallets' collection in MongoDB.
    Each document is keyed by 'wallet_id' and contains the full report,
    raw trades, markets, positions, and computed metrics.
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.collection = db[WALLETS_COLLECTION]

    async def save_wallet(
        self,
        wallet_id: str,
        wallet_address: str,
        report: dict,
        trades: list[dict],
        markets: dict[str, dict],
        positions: list[dict],
        metrics: dict[str, dict],
    ) -> str:
        """
        Save or update the complete wallet document.
        All data is stored in a single document keyed by wallet_id.
        Returns the wallet_id.
        """
        doc = {
            "wallet_id": wallet_id,
            "wallet_address": wallet_address,
            "report": report,
            "trades": trades,
            "markets": markets,
            "positions": positions,
            "metrics": metrics,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

        # Upsert — update existing or insert new
        await self.collection.update_one(
            {"wallet_id": wallet_id},
            {
                "$set": {
                    "wallet_address": wallet_address,
                    "report": report,
                    "trades": trades,
                    "markets": markets,
                    "positions": positions,
                    "metrics": metrics,
                    "updated_at": datetime.now(timezone.utc),
                },
                "$setOnInsert": {
                    "wallet_id": wallet_id,
                    "created_at": datetime.now(timezone.utc),
                },
            },
            upsert=True,
        )

        logger.info(
            f"Saved wallet {wallet_id} to {WALLETS_COLLECTION} "
            f"({len(trades)} trades, {len(markets)} markets, "
            f"{len(positions)} positions, {len(metrics)} metric groups)"
        )
        return wallet_id

    async def get_wallet(self, wallet_id: str) -> dict | None:
        """Retrieve a wallet document by wallet_id."""
        doc = await self.collection.find_one({"wallet_id": wallet_id})
        if doc:
            doc.pop("_id", None)  # Remove MongoDB internal ID
        return doc

    async def get_report(self, wallet_id: str) -> dict | None:
        """Retrieve just the report for a wallet."""
        doc = await self.collection.find_one(
            {"wallet_id": wallet_id},
            {"report": 1, "_id": 0},
        )
        return doc.get("report") if doc else None

    async def get_metrics(self, wallet_id: str, metric_name: str | None = None) -> dict | None:
        """Retrieve metrics for a wallet. Optionally filter by metric name."""
        doc = await self.collection.find_one(
            {"wallet_id": wallet_id},
            {"metrics": 1, "_id": 0},
        )
        if not doc or "metrics" not in doc:
            return None

        if metric_name:
            return doc["metrics"].get(metric_name)
        return doc["metrics"]

    async def wallet_exists(self, wallet_id: str) -> bool:
        """Check if a wallet already exists in the database."""
        count = await self.collection.count_documents({"wallet_id": wallet_id}, limit=1)
        return count > 0

    async def list_wallets(self, limit: int = 50) -> list[dict]:
        """List wallet summaries (wallet_id, address, updated_at)."""
        cursor = self.collection.find(
            {},
            {
                "wallet_id": 1,
                "wallet_address": 1,
                "updated_at": 1,
                "report.total_trades": 1,
                "report.resolved_trades": 1,
                "_id": 0,
            },
        ).sort("updated_at", -1).limit(limit)

        return await cursor.to_list(length=limit)

    async def ensure_indexes(self) -> None:
        """Create database indexes for efficient querying."""
        await self.collection.create_index("wallet_id", unique=True)
        await self.collection.create_index("wallet_address")
        await self.collection.create_index("updated_at")
        logger.info(f"Indexes ensured on {WALLETS_COLLECTION} collection")
