"""
Stage 5 — Contradiction Check.

Finds internal logical inconsistencies between the verdict and source metrics.
Its ONLY job is to find conflicts — not to agree or validate.
"""

from __future__ import annotations

import logging

from eval_agent.config import STAGE_MODELS
from eval_agent.llm_client import LLMClient
from eval_agent.prompts.system import SYSTEM_PROMPT
from eval_agent.prompts.stage5 import build_prompt

logger = logging.getLogger(__name__)

STAGE_NAME = "stage5_contradictions"
MODEL = STAGE_MODELS[STAGE_NAME]

REQUIRED_KEYS = [
    "contradictions",
    "reliability_rating",
    "requires_human_review",
]

VALID_RATINGS = {"high", "medium", "low"}


def run(
    stage4_result: dict,
    compressed_metrics: dict,
    llm: LLMClient,
) -> tuple[dict, dict]:
    """
    Execute Stage 5 — Contradiction Check.

    Args:
        stage4_result: Output from Stage 4 (Final Verdict).
        compressed_metrics: The metrics sub-object from the compressed wallet doc.
        llm: Initialized LLM client.

    Returns:
        (stage_result, usage) tuple.
    """
    logger.info(f"▶ Stage 5: Contradiction Check [{MODEL}]")

    user_prompt = build_prompt(stage4_result, compressed_metrics)
    result, usage = llm.call(MODEL, SYSTEM_PROMPT, user_prompt)

    # Validate required keys
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        logger.warning(f"Stage 5 missing keys: {missing}")

    # Validate reliability rating
    rating = result.get("reliability_rating", "unknown")
    if rating not in VALID_RATINGS:
        logger.warning(
            f"Stage 5: Invalid reliability_rating '{rating}', defaulting to 'low'"
        )
        result["reliability_rating"] = "low"

    # Log results
    contradictions = result.get("contradictions", [])
    logger.info(
        f"✓ Stage 5 complete — "
        f"contradictions={len(contradictions)}, "
        f"reliability={result.get('reliability_rating')}, "
        f"human_review={result.get('requires_human_review')}"
    )

    return result, usage
