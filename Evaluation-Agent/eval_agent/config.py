"""
Configuration for the Wallet Copyability Evaluator.
Loads environment variables and defines system constants.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── MongoDB ─────────────────────────────────────────────────────────────────

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "Hackathon")
WALLETS_COLLECTION = os.getenv("WALLETS_COLLECTION", "wallets")

# ─── OpenRouter (LLM Gateway) ────────────────────────────────────────────────

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# ─── Upstash Redis (Job Queue) ───────────────────────────────────────────────

UPSTASH_REDIS_URL = os.getenv("UPSTASH_REDIS_URL", "")
REDIS_EVAL_QUEUE_KEY = os.getenv("REDIS_EVAL_QUEUE_KEY", "wallets-to-eval")
REDIS_DEAD_LETTER_KEY = os.getenv("REDIS_DEAD_LETTER_KEY", "eval_dead_letters")
REDIS_POLL_INTERVAL = int(os.getenv("REDIS_POLL_INTERVAL", "5"))

# ─── Evaluation Settings ─────────────────────────────────────────────────────

REPORT_TTL_HOURS = int(os.getenv("REPORT_TTL_HOURS", "24"))

# Max trades to keep in compressed doc (first N + last N)
TRADE_WINDOW_SIZE = 20

# ─── Model Selection Per Stage ───────────────────────────────────────────────
# All stages run at temperature 0 for deterministic output.

STAGE_MODELS = {
    "stage1_behavior":       os.getenv("STAGE1_MODEL", "google/gemini-2.5-flash"),
    "stage2_financial":      os.getenv("STAGE2_MODEL", "google/gemini-2.5-pro"),
    "stage3_sectors":        os.getenv("STAGE3_MODEL", "google/gemini-2.5-flash"),
    "stage4_verdict":        os.getenv("STAGE4_MODEL", "google/gemini-2.5-flash"),
    "stage5_contradictions": os.getenv("STAGE5_MODEL", "google/gemini-2.5-flash"),
}

LLM_TEMPERATURE = 0
LLM_MAX_RETRIES = 3

# ─── Approximate Cost Per 1M Tokens (for logging) ────────────────────────────

MODEL_COSTS_PER_M = {
    "google/gemini-2.5-pro":    {"input": 1.25, "output": 10.00},
    "google/gemini-2.5-flash":  {"input": 0.30, "output": 2.50},
    "anthropic/claude-sonnet-4": {"input": 3.00, "output": 15.00},
}
