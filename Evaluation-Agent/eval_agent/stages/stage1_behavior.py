"""
Stage 1 — Behavior Fingerprinting.

Identifies algorithmic vs human trading, classifies strategy,
assesses insider likelihood, and provides preliminary copyability signal.
"""

from __future__ import annotations

import logging

from eval_agent.config import STAGE_MODELS
from eval_agent.llm_client import LLMClient
from eval_agent.prompts.system import SYSTEM_PROMPT
from eval_agent.prompts.stage1 import build_prompt

logger = logging.getLogger(__name__)

STAGE_NAME = "stage1_behavior"
MODEL = STAGE_MODELS[STAGE_NAME]

# Required top-level keys in the output
REQUIRED_KEYS = [
    "is_algorithmic",
    "evidence",
    "bot_confidence",
    "strategy_classification",
    "insider_likelihood",
    "trader_profile",
]


def run(compressed_doc: dict, llm: LLMClient) -> tuple[dict, dict]:
    """
    Execute Stage 1 — Behavior Fingerprinting.

    Args:
        compressed_doc: Compressed wallet document from data_prep.
        llm: Initialized LLM client.

    Returns:
        (stage_result, usage) tuple.
    """
    logger.info(f"▶ Stage 1: Behavior Fingerprinting [{MODEL}]")

    user_prompt = build_prompt(compressed_doc)
    result, usage = llm.call(MODEL, SYSTEM_PROMPT, user_prompt)

    # Validate required keys
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        logger.warning(f"Stage 1 missing keys: {missing}")

    # Validate evidence count
    evidence = result.get("evidence", [])
    if len(evidence) < 5:
        logger.warning(
            f"Stage 1: Only {len(evidence)} evidence items (minimum 5 required)"
        )

    logger.info(
        f"✓ Stage 1 complete — "
        f"bot_confidence={result.get('bot_confidence', '?')}, "
        f"strategy={result.get('strategy_classification', '?')}"
    )

    return result, usage
