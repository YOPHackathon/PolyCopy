"""
Stage 3 — Sector Analysis.

Re-classifies markets independently, compares against stored classification,
and identifies best/worst sectors to copy.
"""

from __future__ import annotations

import logging

from eval_agent.config import STAGE_MODELS
from eval_agent.llm_client import LLMClient
from eval_agent.prompts.system import SYSTEM_PROMPT
from eval_agent.prompts.stage3 import build_prompt

logger = logging.getLogger(__name__)

STAGE_NAME = "stage3_sectors"
MODEL = STAGE_MODELS[STAGE_NAME]

REQUIRED_KEYS = [
    "reclassified_markets",
    "sector_analysis",
    "best_sector_to_copy",
    "worst_sector_to_copy",
]


def run(compressed_doc: dict, llm: LLMClient) -> tuple[dict, dict]:
    """
    Execute Stage 3 — Sector Analysis.

    Args:
        compressed_doc: Compressed wallet document from data_prep.
        llm: Initialized LLM client.

    Returns:
        (stage_result, usage) tuple.
    """
    logger.info(f"▶ Stage 3: Sector Analysis [{MODEL}]")

    user_prompt = build_prompt(compressed_doc)
    result, usage = llm.call(MODEL, SYSTEM_PROMPT, user_prompt)

    # Validate required keys
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        logger.warning(f"Stage 3 missing keys: {missing}")

    # Log key results
    best = result.get("best_sector_to_copy", {}).get("sector", "?")
    worst = result.get("worst_sector_to_copy", {}).get("sector", "?")
    mismatches = len(result.get("classification_mismatches", []))

    logger.info(
        f"✓ Stage 3 complete — "
        f"best_sector={best}, worst_sector={worst}, "
        f"mismatches={mismatches}"
    )

    return result, usage
