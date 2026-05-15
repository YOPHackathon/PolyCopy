"""
Stage 4 — Final Verdict.

Synthesizes stages 1-3 into a definitive copyability verdict.
Starts from NO and requires explicit evidence to upgrade.
"""

from __future__ import annotations

import logging

from eval_agent.config import STAGE_MODELS
from eval_agent.llm_client import LLMClient
from eval_agent.prompts.system import SYSTEM_PROMPT
from eval_agent.prompts.stage4 import build_prompt

logger = logging.getLogger(__name__)

STAGE_NAME = "stage4_verdict"
MODEL = STAGE_MODELS[STAGE_NAME]

REQUIRED_KEYS = [
    "copyable",
    "scores",
    "red_flags",
    "recommendation",
]

VALID_COPYABLE_VALUES = {"YES", "NO", "CONDITIONAL"}


def run(
    stage1_result: dict,
    stage2_result: dict,
    stage3_result: dict,
    llm: LLMClient,
) -> tuple[dict, dict]:
    """
    Execute Stage 4 — Final Verdict.

    Args:
        stage1_result: Output from Stage 1 (Behavior Fingerprinting).
        stage2_result: Output from Stage 2 (Financial Reality Check).
        stage3_result: Output from Stage 3 (Sector Analysis).
        llm: Initialized LLM client.

    Returns:
        (stage_result, usage) tuple.
    """
    logger.info(f"▶ Stage 4: Final Verdict [{MODEL}]")

    user_prompt = build_prompt(stage1_result, stage2_result, stage3_result)
    result, usage = llm.call(MODEL, SYSTEM_PROMPT, user_prompt)

    # Validate required keys
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        logger.warning(f"Stage 4 missing keys: {missing}")

    # Validate copyable value
    copyable = result.get("copyable", "UNKNOWN")
    if copyable not in VALID_COPYABLE_VALUES:
        logger.warning(
            f"Stage 4: Invalid copyable value '{copyable}', defaulting to NO"
        )
        result["copyable"] = "NO"

    # Log verdict
    scores = result.get("scores", {})
    viability = scores.get("copy_viability", {}).get("value", "?")

    logger.info(
        f"✓ Stage 4 complete — "
        f"copyable={result.get('copyable')}, "
        f"copy_viability={viability}/10, "
        f"red_flags={len(result.get('red_flags', []))}"
    )

    return result, usage
