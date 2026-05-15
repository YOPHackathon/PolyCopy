"""
Stage 2 — Financial Reality Check.

Verifies financial viability of copying with hard math.
Uses pre-computed metrics AND raw trade history for cross-validation.
"""

from __future__ import annotations

import logging

from eval_agent.config import STAGE_MODELS
from eval_agent.llm_client import LLMClient
from eval_agent.prompts.system import SYSTEM_PROMPT
from eval_agent.prompts.stage2 import build_prompt

logger = logging.getLogger(__name__)

STAGE_NAME = "stage2_financial"
MODEL = STAGE_MODELS[STAGE_NAME]

REQUIRED_KEYS = [
    "adjusted_roi",
    "copier_ev",
    "statistical_sufficiency",
    "max_drawdown_300",
    "win_rate_trend",
    "copy_sim_consistency",
]


def run(compressed_doc: dict, llm: LLMClient) -> tuple[dict, dict]:
    """
    Execute Stage 2 — Financial Reality Check.

    Args:
        compressed_doc: Compressed wallet document from data_prep.
        llm: Initialized LLM client.

    Returns:
        (stage_result, usage) tuple.
    """
    logger.info(f"▶ Stage 2: Financial Reality Check [{MODEL}]")

    user_prompt = build_prompt(compressed_doc)
    result, usage = llm.call(MODEL, SYSTEM_PROMPT, user_prompt)

    # Validate required keys
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        logger.warning(f"Stage 2 missing keys: {missing}")

    # Log key financial results
    copier_ev = result.get("copier_ev", {})
    ev_result = copier_ev.get("result", "?")
    sufficient = result.get("statistical_sufficiency", {}).get("sufficient", "?")

    logger.info(
        f"✓ Stage 2 complete — "
        f"copier_ev={ev_result}, "
        f"stat_sufficient={sufficient}"
    )

    return result, usage
