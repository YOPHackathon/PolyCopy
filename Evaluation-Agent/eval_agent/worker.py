"""
Upstash Redis queue worker for the Wallet Copyability Evaluator.

Polls the wallets-to-eval Redis list for wallet IDs (literal strings).
For each wallet, fetches the document from MongoDB, runs the 5-stage
LLM evaluation pipeline, and stores the report on the existing wallet record.

Usage:
    python -m eval_agent.worker           # Start polling
    python -m eval_agent.worker --once    # Process one job and exit
    python -m eval_agent.worker --push WALLET_ID  # Push a wallet to the queue
"""

from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
import time
from datetime import datetime, timezone, timedelta

import redis
from pymongo import MongoClient, DESCENDING

from eval_agent.config import (
    UPSTASH_REDIS_URL,
    REDIS_EVAL_QUEUE_KEY,
    REDIS_DEAD_LETTER_KEY,
    REDIS_POLL_INTERVAL,
    MONGODB_URI,
    MONGODB_DB_NAME,
    WALLETS_COLLECTION,
    REPORT_TTL_HOURS,
)
from eval_agent.llm_client import LLMClient, LLMError
from eval_agent.pipeline import run_pipeline
from eval_agent.data_prep import InsufficientDataError

# ─── Logging Setup ──────────────────────────────────────────────────────────

FILE_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
CONSOLE_FORMAT = "%(message)s"

root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# Remove existing handlers
for handler in root_logger.handlers[:]:
    root_logger.removeHandler(handler)

# File Handler (Detailed)
import os
os.makedirs("logs", exist_ok=True)
file_handler = logging.FileHandler("logs/eval_agent.log")
file_handler.setFormatter(logging.Formatter(FILE_FORMAT))
root_logger.addHandler(file_handler)

# Console Handler (Lean)
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))
root_logger.addHandler(console_handler)

logger = logging.getLogger(__name__)

# Console Colors
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


# ─── Redis Queue ─────────────────────────────────────────────────────────────


class RedisQueue:
    """
    Redis-backed job queue for wallet evaluation.
    Queue items are literal strings (wallet_id), NOT JSON.
    """

    def __init__(self, redis_url: str):
        self.client = redis.from_url(redis_url, decode_responses=True)
        logger.info("Connected to Upstash Redis")

    def pop_job_nonblocking(self) -> str | None:
        """
        Pop the next wallet_id from the eval queue.
        Returns None if queue is empty. Item is a literal string.
        """
        wallet_id = self.client.rpop(REDIS_EVAL_QUEUE_KEY)
        if wallet_id is not None:
            logger.info(f"Popped wallet_id: {wallet_id}")
        return wallet_id

    def push_job(self, wallet_id: str) -> int:
        """Push a wallet_id to the eval queue. Returns new queue length."""
        length = self.client.lpush(REDIS_EVAL_QUEUE_KEY, wallet_id)
        logger.info(f"Pushed {wallet_id} to eval queue (depth: {length})")
        return length

    def push_dead_letter(
        self, wallet_id: str, error: str, failed_stage: str = ""
    ) -> None:
        """Push a failed evaluation to the dead letter queue."""
        payload = json.dumps({
            "wallet_id": wallet_id,
            "error": error,
            "failed_stage": failed_stage,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        self.client.lpush(REDIS_DEAD_LETTER_KEY, payload)
        logger.warning(
            f"{RED}☠ Dead-lettered: {wallet_id} — {error} "
            f"(stage: {failed_stage or 'pre-pipeline'}){RESET}"
        )

    def queue_length(self) -> int:
        """Return the current number of items in the eval queue."""
        return self.client.llen(REDIS_EVAL_QUEUE_KEY)

    def ping(self) -> bool:
        """Test the Redis connection."""
        try:
            return self.client.ping()
        except Exception:
            return False


# ─── MongoDB ─────────────────────────────────────────────────────────────────


class WalletStore:
    """
    MongoDB interface for reading wallet documents and writing evaluation reports.
    Reports are stored as a `copyability_eval` field on the existing wallet document.
    """

    def __init__(self, uri: str = MONGODB_URI, db_name: str = MONGODB_DB_NAME):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.db = self.client[db_name]
        self.wallets = self.db[WALLETS_COLLECTION]
        logger.info(f"Connected to MongoDB ({db_name}.{WALLETS_COLLECTION})")
        self._ensure_indexes()

    def _ensure_indexes(self):
        """Create indexes for evaluation queries."""
        try:
            self.wallets.create_index("copyability_eval.evaluated_at")
            self.wallets.create_index("copyability_eval.stages.verdict.copyable")
            self.wallets.create_index(
                [("copyability_eval.stages.verdict.scores.copy_viability.value", DESCENDING)]
            )
            logger.info("MongoDB indexes ensured")
        except Exception as e:
            logger.warning(f"Index creation warning: {e}")

    def fetch_wallet(self, wallet_id: str) -> dict | None:
        """Fetch a wallet document by wallet_id."""
        doc = self.wallets.find_one({"wallet_id": wallet_id})
        if doc:
            # Convert ObjectId to string for JSON serialization
            doc["_id"] = str(doc["_id"])
            logger.info(f"Fetched wallet: {wallet_id}")
        else:
            logger.warning(f"Wallet not found: {wallet_id}")
        return doc

    def has_fresh_report(self, wallet_id: str) -> bool:
        """
        Check if a wallet already has a copyability_eval that is less than
        REPORT_TTL_HOURS old.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(hours=REPORT_TTL_HOURS)
        doc = self.wallets.find_one(
            {"wallet_id": wallet_id},
            {"copyability_eval.evaluated_at": 1},
        )
        if not doc:
            return False

        eval_data = doc.get("copyability_eval")
        if not eval_data:
            return False

        evaluated_at = eval_data.get("evaluated_at")
        if not evaluated_at:
            return False

        try:
            if isinstance(evaluated_at, str):
                eval_time = datetime.fromisoformat(evaluated_at.replace("Z", "+00:00"))
            else:
                eval_time = evaluated_at
            return eval_time > cutoff
        except (ValueError, TypeError):
            return False

    def save_report(self, wallet_id: str, report: dict) -> None:
        """
        Save the evaluation report to the existing wallet document
        as the `copyability_eval` field.
        """
        result = self.wallets.update_one(
            {"wallet_id": wallet_id},
            {"$set": {"copyability_eval": report}},
        )
        if result.modified_count > 0:
            logger.info(f"{GREEN}✓ Report saved for {wallet_id}{RESET}")
        else:
            logger.warning(
                f"{YELLOW}Report save: matched={result.matched_count}, "
                f"modified={result.modified_count} for {wallet_id}{RESET}"
            )


# ─── Job Processing ──────────────────────────────────────────────────────────


def process_job(
    queue: RedisQueue,
    store: WalletStore,
    llm: LLMClient,
    wallet_id: str,
) -> None:
    """Process a single wallet evaluation job."""

    logger.info(f"\n{CYAN}{BOLD}━━━ Processing: {wallet_id} ━━━{RESET}")

    # Check for fresh existing report
    if store.has_fresh_report(wallet_id):
        logger.info(
            f"{BLUE}⏭ Skipping {wallet_id} — report is less than "
            f"{REPORT_TTL_HOURS}h old{RESET}"
        )
        return

    # Fetch wallet document
    wallet_doc = store.fetch_wallet(wallet_id)
    if wallet_doc is None:
        queue.push_dead_letter(
            wallet_id, "WALLET_NOT_FOUND", "pre-pipeline"
        )
        return

    # Run the 5-stage pipeline
    try:
        report = run_pipeline(wallet_doc, llm)
        store.save_report(wallet_id, report)

    except InsufficientDataError as e:
        queue.push_dead_letter(wallet_id, str(e), "data_quality_gate")

    except LLMError as e:
        # Determine which stage failed from the error message
        failed_stage = "unknown"
        for stage_num in range(1, 6):
            if f"Stage {stage_num}" in str(e) or f"stage{stage_num}" in str(e):
                failed_stage = f"stage{stage_num}"
                break
        queue.push_dead_letter(wallet_id, str(e), failed_stage)

    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        logger.error(f"{RED}✗ Unexpected error for {wallet_id}: {error_msg}{RESET}")
        queue.push_dead_letter(wallet_id, error_msg, "unexpected")


# ─── Worker Loop ─────────────────────────────────────────────────────────────


def worker_loop(queue: RedisQueue, store: WalletStore, llm: LLMClient) -> None:
    """
    Main worker loop — continuously polls the Redis queue for wallet IDs.
    Gracefully shuts down on SIGINT/SIGTERM.
    """
    shutdown = False

    def _signal_handler(sig, frame):
        nonlocal shutdown
        logger.info("\nShutdown signal received, finishing current job...")
        shutdown = True

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    logger.info(
        f"\n{GREEN}{BOLD}"
        f"┌────────────────────────────────────────────┐\n"
        f"│  Evaluation Agent Worker Started            │\n"
        f"│  Queue: {REDIS_EVAL_QUEUE_KEY:<33}│\n"
        f"│  Poll interval: {REDIS_POLL_INTERVAL}s{' '*26}│\n"
        f"│  Queue depth: {queue.queue_length()}{' '*28}│\n"
        f"└────────────────────────────────────────────┘{RESET}"
    )

    while not shutdown:
        wallet_id = queue.pop_job_nonblocking()

        if wallet_id is None:
            time.sleep(REDIS_POLL_INTERVAL)
            continue

        process_job(queue, store, llm, wallet_id)

    logger.info(f"{YELLOW}Worker shut down gracefully{RESET}")


# ─── CLI ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="Wallet Copyability Evaluator — processes wallets from Upstash Redis"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process a single wallet and exit (don't loop)",
    )
    parser.add_argument(
        "--push",
        metavar="WALLET_ID",
        help="Push a wallet_id to the eval queue (don't process, just enqueue)",
    )
    parser.add_argument(
        "--depth",
        action="store_true",
        help="Print the current queue depth and exit",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # ─── Validate Redis ──────────────────────────────────────────────────

    if not UPSTASH_REDIS_URL:
        logger.error(
            f"{RED}UPSTASH_REDIS_URL not set in environment. "
            f"Check your .env file.{RESET}"
        )
        sys.exit(1)

    queue = RedisQueue(UPSTASH_REDIS_URL)

    if not queue.ping():
        logger.error(
            f"{RED}Cannot connect to Upstash Redis. "
            f"Check UPSTASH_REDIS_URL.{RESET}"
        )
        sys.exit(1)

    # ─── Command Modes ───────────────────────────────────────────────────

    if args.push:
        queue.push_job(args.push)
        print(f"Pushed: {args.push} (queue depth: {queue.queue_length()})")
        return

    if args.depth:
        print(f"Queue depth: {queue.queue_length()}")
        return

    # ─── Worker Mode ─────────────────────────────────────────────────────

    store = WalletStore()
    llm = LLMClient()

    if args.once:
        wallet_id = queue.pop_job_nonblocking()
        if wallet_id is None:
            logger.info("Queue is empty — nothing to process")
            return
        process_job(queue, store, llm, wallet_id)
    else:
        worker_loop(queue, store, llm)


if __name__ == "__main__":
    main()
