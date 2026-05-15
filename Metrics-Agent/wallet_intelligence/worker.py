"""
Upstash Redis queue worker for the Wallet Intelligence pipeline.

Polls an Upstash Redis list for wallet analysis jobs.
Each job is a JSON object: {"address": "0x..."}
The "address" key contains the proxyWallet address to analyze.
Results are written back to a results hash keyed by wallet_id.

Usage:
    python -m wallet_intelligence.worker           # Start polling
    python -m wallet_intelligence.worker --once     # Process one job and exit
"""

from __future__ import annotations

import asyncio
import json
import logging
import argparse
import signal
import sys
from datetime import datetime, timezone

import redis

from wallet_intelligence.config import (
    UPSTASH_REDIS_URL,
    REDIS_QUEUE_KEY,
    REDIS_RESULTS_KEY,
    REDIS_EVAL_QUEUE_KEY,
    REDIS_POLL_INTERVAL,
    MONGODB_URI,
    MONGODB_DB_NAME,
)
from wallet_intelligence.main import analyze_wallet
from wallet_intelligence.utils.db import WalletDB
from motor.motor_asyncio import AsyncIOMotorClient

# ─── Logging Setup ──────────────────────────────────────────────────────────

# Define formats
FILE_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
CONSOLE_FORMAT = "%(message)s"  # Clean console format

# Base logger configuration
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# Remove existing handlers
for handler in root_logger.handlers[:]:
    root_logger.removeHandler(handler)

# File Handler (Detailed) - logs directory is created in main.py
file_handler = logging.FileHandler("logs/agent.log")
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


class RedisQueue:
    """
    Simple Redis-backed job queue using lists.
    Jobs are pushed with LPUSH, consumed with BRPOP (FIFO).
    """

    def __init__(self, redis_url: str):
        self.client = redis.from_url(redis_url, decode_responses=True)
        logger.info("Connected to Upstash Redis")

    def push_job(self, job: dict) -> int:
        """
        Push a new wallet analysis job to the queue.
        Returns the new queue length.
        """
        payload = json.dumps(job)
        length = self.client.lpush(REDIS_QUEUE_KEY, payload)
        logger.info(f"Pushed job to queue: {job.get('address', '?')} (queue length: {length})")
        return length

    def pop_job(self, timeout: int = 0) -> dict | None:
        """
        Pop the next job from the queue (blocking).
        Returns None if timeout expires with no job.
        timeout=0 means block forever.
        """
        result = self.client.brpop(REDIS_QUEUE_KEY, timeout=timeout)
        if result is None:
            return None

        _key, payload = result
        try:
            job = json.loads(payload)
            logger.info(f"Popped job: {job.get('address', '?')}")
            return job
        except json.JSONDecodeError as e:
            logger.error(f"Invalid job payload: {payload} — {e}")
            return None

    def pop_job_nonblocking(self) -> dict | None:
        """Pop a job without blocking. Returns None if queue is empty."""
        payload = self.client.rpop(REDIS_QUEUE_KEY)
        if payload is None:
            return None

        try:
            job = json.loads(payload)
            logger.info(f"Popped job: {job.get('address', '?')}")
            return job
        except json.JSONDecodeError as e:
            logger.error(f"Invalid job payload: {payload} — {e}")
            return None

    def save_result(self, wallet_id: str, result: dict) -> None:
        """Save a completed analysis result to the results hash."""
        payload = json.dumps(result, default=str)
        self.client.hset(REDIS_RESULTS_KEY, wallet_id, payload)
        logger.info(f"Saved result for {wallet_id}")

    def push_to_eval(self, wallet_id: str) -> None:
        """Push a wallet_id to the evaluation queue for further processing."""
        self.client.lpush(REDIS_EVAL_QUEUE_KEY, wallet_id)
        logger.info(f"{MAGENTA}{BOLD}>>> PUSHED TO EVAL QUEUE: {wallet_id}{RESET}")

    def set_status(self, wallet_id: str, status: str, details: str = "") -> None:
        """Set the processing status for a wallet job."""
        status_data = json.dumps({
            "status": status,
            "details": details,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        self.client.hset(f"{REDIS_RESULTS_KEY}:status", wallet_id, status_data)

    def get_result(self, wallet_id: str) -> dict | None:
        """Retrieve a completed result by wallet_id."""
        payload = self.client.hget(REDIS_RESULTS_KEY, wallet_id)
        if payload is None:
            return None
        return json.loads(payload)

    def get_status(self, wallet_id: str) -> dict | None:
        """Get the processing status for a wallet_id."""
        payload = self.client.hget(f"{REDIS_RESULTS_KEY}:status", wallet_id)
        if payload is None:
            return None
        return json.loads(payload)

    def queue_length(self) -> int:
        """Return the current number of jobs in the queue."""
        return self.client.llen(REDIS_QUEUE_KEY)

    def ping(self) -> bool:
        """Test the Redis connection."""
        try:
            return self.client.ping()
        except Exception:
            return False


# ─── Worker Loop ─────────────────────────────────────────────────────────────


async def process_job(queue: RedisQueue, job: dict) -> None:
    """Process a single wallet analysis job."""
    wallet_address = job.get("address", "")
    wallet_id = job.get("wallet_id", wallet_address)  # fallback to address

    if not wallet_address:
        logger.error(f"Job missing 'address' field: {job}")
        return

    # Check for existing analysis in MongoDB
    try:
        mongo_client = AsyncIOMotorClient(MONGODB_URI, serverSelectionTimeoutMS=2000)
        db = mongo_client[MONGODB_DB_NAME]
        wallet_db = WalletDB(db)
        
        if await wallet_db.wallet_exists(wallet_id):
            logger.info(f"{BLUE}⏭️  Wallet {wallet_id} already exists in DB. Skipping analysis and evaluation.{RESET}")
            queue.set_status(wallet_id, "completed", "Skipped: Already exists in database")
            mongo_client.close()
            return
            
        mongo_client.close()
    except Exception as e:
        logger.warning(f"Failed to check wallet existence in DB: {e}. Proceeding with analysis.")

    logger.info(f"Processing wallet {wallet_address} (ID: {wallet_id})")
    queue.set_status(wallet_id, "processing")

    try:
        report = await analyze_wallet(wallet_address, wallet_id)
        queue.save_result(wallet_id, report)

        # If PnL is positive AND saved to DB, push to eval queue
        pnl = report.get("performance", {}).get("total_pnl_usd", 0.0)
        saved = report.get("saved_to_db", False)
        
        if pnl > 0 and saved:
            logger.info(f"{GREEN}{BOLD}💰 Profitable wallet (${pnl}) saved to DB. Pushing to eval queue...{RESET}")
            queue.push_to_eval(wallet_id)
        elif pnl > 0 and not saved:
            logger.warning(f"{YELLOW}⚠️ Wallet is profitable but was NOT saved to DB. Skipping eval queue.{RESET}")
        else:
            logger.info(f"{BLUE}📉 Wallet PnL is ${pnl}. Skipping eval queue.{RESET}")

        queue.set_status(wallet_id, "completed")
        logger.info(f"✓ Completed analysis for {wallet_address}")

    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        logger.error(f"✗ Failed analysis for {wallet_address}: {error_msg}")
        queue.set_status(wallet_id, "failed", details=error_msg)
        queue.save_result(wallet_id, {
            "wallet_address": wallet_address,
            "error": error_msg,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        })


async def worker_loop(queue: RedisQueue) -> None:
    """
    Main worker loop — continuously polls the Redis queue for jobs.
    Gracefully shuts down on SIGINT/SIGTERM.
    """
    shutdown = False

    def _signal_handler(sig, frame):
        nonlocal shutdown
        logger.info("Shutdown signal received, finishing current job...")
        shutdown = True

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    logger.info(f"Worker started — polling '{REDIS_QUEUE_KEY}' every {REDIS_POLL_INTERVAL}s")
    logger.info(f"Queue depth: {queue.queue_length()} jobs pending")

    while not shutdown:
        job = queue.pop_job_nonblocking()

        if job is None:
            # No jobs available, wait before polling again
            await asyncio.sleep(REDIS_POLL_INTERVAL)
            continue

        await process_job(queue, job)

    logger.info("Worker shut down gracefully")


# ─── CLI ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="Wallet Intelligence Queue Worker — processes jobs from Upstash Redis"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process a single job and exit (don't loop)",
    )
    parser.add_argument(
        "--push",
        metavar="WALLET_ADDRESS",
        help="Push a wallet address to the queue (don't process, just enqueue)",
    )
    parser.add_argument(
        "--push-id",
        metavar="WALLET_ID",
        default=None,
        help="Optional wallet_id when using --push",
    )
    parser.add_argument(
        "--status",
        metavar="WALLET_ID",
        help="Check the processing status of a wallet_id",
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

    if not UPSTASH_REDIS_URL:
        logger.error("UPSTASH_REDIS_URL not set in environment. Check your .env file.")
        sys.exit(1)

    queue = RedisQueue(UPSTASH_REDIS_URL)

    if not queue.ping():
        logger.error("Cannot connect to Upstash Redis. Check UPSTASH_REDIS_URL.")
        sys.exit(1)

    # ─── Command modes ──────────────────────────────────────────────────

    if args.push:
        job = {
            "address": args.push,
            "wallet_id": args.push_id or args.push,
        }
        queue.push_job(job)
        print(f"Pushed: {args.push} (queue depth: {queue.queue_length()})")
        return

    if args.status:
        status = queue.get_status(args.status)
        if status:
            print(json.dumps(status, indent=2))
        else:
            print(f"No status found for wallet_id: {args.status}")
        return

    if args.depth:
        print(f"Queue depth: {queue.queue_length()}")
        return

    # ─── Worker mode ────────────────────────────────────────────────────

    if args.once:
        job = queue.pop_job_nonblocking()
        if job is None:
            logger.info("Queue is empty — nothing to process")
            return
        asyncio.run(process_job(queue, job))
    else:
        asyncio.run(worker_loop(queue))


if __name__ == "__main__":
    main()
