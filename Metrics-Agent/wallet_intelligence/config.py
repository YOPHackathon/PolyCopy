"""
Configuration for the Wallet Intelligence Gatherer.
Loads environment variables and defines system constants.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── Analysis Parameters ────────────────────────────────────────────────────

COPY_DELAY_SECONDS = 3          # Seconds after wallet trade to simulate copy entry
COPY_SAMPLE_SIZE = 20           # Number of trades to sample for copy simulation
LOOKBACK_DAYS = 180             # Only analyze trades from the last N days
ROLLING_WINRATE_WINDOW = 10     # Sliding window size for rolling win rate
COPY_SIMULATION_SIZE_USD = 100  # Simulated copy bet size in USD
MAX_TRADES_PER_WALLET = 100     # Hard cap on number of trades to fetch
MAX_POSITIONS_PER_WALLET = 10000 # Hard cap on number of positions to fetch

# Copy Simulation Friction (Constants for historical simulation)
SIM_FIXED_SPREAD = float(os.getenv("SIM_FIXED_SPREAD", "0.015"))
SIM_FIXED_SLIPPAGE = float(os.getenv("SIM_FIXED_SLIPPAGE", "0.005"))

# ─── API Base URLs ───────────────────────────────────────────────────────────

GAMMA_BASE = "https://gamma-api.polymarket.com"
CLOB_BASE = "https://clob.polymarket.com"
DATA_API_BASE = "https://data-api.polymarket.com"

# ─── Pagination ──────────────────────────────────────────────────────────────

API_PAGE_LIMIT = 500            # Max records per API page
FETCH_CONCURRENCY = 30          # Max concurrent API requests

# ─── MongoDB ─────────────────────────────────────────────────────────────────

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "Hackathon")

# Cache TTLs in seconds
CACHE_TTL_TRADES = 86400        # 24 hours
CACHE_TTL_POSITIONS = 86400     # 24 hours
CACHE_TTL_PRICES = 86400        # 24 hours
CACHE_TTL_MARKETS = 604800      # 7 days (resolved markets never expire)

# ─── LLM (OpenRouter) ────────────────────────────────────────────────────────

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")

# ─── Upstash Redis (Job Queue) ───────────────────────────────────────────────

UPSTASH_REDIS_URL = os.getenv("UPSTASH_REDIS_URL", "")
REDIS_QUEUE_KEY = os.getenv("REDIS_QUEUE_KEY", "wallet_jobs")
REDIS_RESULTS_KEY = os.getenv("REDIS_RESULTS_KEY", "wallet_results")
REDIS_EVAL_QUEUE_KEY = os.getenv("REDIS_EVAL_QUEUE_KEY", "wallets-to-eval")
REDIS_POLL_INTERVAL = int(os.getenv("REDIS_POLL_INTERVAL", "5"))  # seconds

# ─── Sizing Buckets ─────────────────────────────────────────────────────────

SIZE_BUCKET_SMALL = 100         # < $100
SIZE_BUCKET_MEDIUM = 500        # $100 - $500
                                # > $500 = large
