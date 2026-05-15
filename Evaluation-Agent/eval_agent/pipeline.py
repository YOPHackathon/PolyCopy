"""
5-Stage LLM Evaluation Pipeline Orchestrator.

Runs stages 1-5 sequentially, each feeding into the next.
Aggregates all outputs into a single report document.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from eval_agent.data_prep import (
    compress_wallet_doc,
    validate_data_quality,
    InsufficientDataError,
)
from eval_agent.llm_client import LLMClient, LLMError
from eval_agent.stages import (
    stage1_behavior,
    stage2_financial,
    stage3_sectors,
    stage4_verdict,
    stage5_contradictions,
)

logger = logging.getLogger(__name__)

# Console Colors
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
RESET = "\033[0m"


def run_pipeline(wallet_doc: dict, llm: LLMClient) -> dict:
    """
    Run the full 5-stage copyability evaluation pipeline.

    Args:
        wallet_doc: Raw MongoDB wallet document.
        llm: Initialized LLM client.

    Returns:
        Complete evaluation report dict ready for MongoDB insertion.

    Raises:
        InsufficientDataError: If wallet fails data quality gate.
        LLMError: If any stage fails after retries.
    """
    wallet_id = wallet_doc.get("wallet_id", "unknown")
    wallet_address = wallet_doc.get("wallet_address", "unknown")

    logger.info(
        f"\n{MAGENTA}{BOLD}"
        f"{'='*60}\n"
        f"  EVALUATION PIPELINE: {wallet_address}\n"
        f"{'='*60}{RESET}"
    )

    # ─── Data Quality Gate ────────────────────────────────────────────────
    is_valid, reason = validate_data_quality(wallet_doc)
    if not is_valid:
        raise InsufficientDataError(reason)

    # ─── Compress Document ────────────────────────────────────────────────
    compressed = compress_wallet_doc(wallet_doc)

    # ─── Snapshot cost before this wallet ──────────────────────────────────
    cost_before = llm.get_session_usage()["estimated_cost_usd"]

    # ─── Token Usage Tracking ─────────────────────────────────────────────
    usage_tracker = {}

    # ─── Stage 1: Behavior Fingerprinting ─────────────────────────────────
    try:
        stage1_result, stage1_usage = stage1_behavior.run(compressed, llm)
        usage_tracker["stage1"] = stage1_usage
    except LLMError as e:
        raise LLMError(f"stage1_behavior: {e}") from e

    # ─── Stage 2: Financial Reality Check ─────────────────────────────────
    try:
        stage2_result, stage2_usage = stage2_financial.run(compressed, llm)
        usage_tracker["stage2"] = stage2_usage
    except LLMError as e:
        raise LLMError(f"stage2_financial: {e}") from e

    # ─── Stage 3: Sector Analysis ─────────────────────────────────────────
    try:
        stage3_result, stage3_usage = stage3_sectors.run(compressed, llm)
        usage_tracker["stage3"] = stage3_usage
    except LLMError as e:
        raise LLMError(f"stage3_sectors: {e}") from e

    # ─── Stage 4: Final Verdict ───────────────────────────────────────────
    try:
        stage4_result, stage4_usage = stage4_verdict.run(
            stage1_result, stage2_result, stage3_result, llm
        )
        usage_tracker["stage4"] = stage4_usage
    except LLMError as e:
        raise LLMError(f"stage4_verdict: {e}") from e

    # ─── Stage 5: Contradiction Check ─────────────────────────────────────
    try:
        stage5_result, stage5_usage = stage5_contradictions.run(
            stage4_result, compressed.get("metrics", {}), llm
        )
        usage_tracker["stage5"] = stage5_usage
    except LLMError as e:
        raise LLMError(f"stage5_contradictions: {e}") from e

    # ─── Aggregate Report ─────────────────────────────────────────────────
    total_input = sum(u.get("input_tokens", 0) for u in usage_tracker.values())
    total_output = sum(u.get("output_tokens", 0) for u in usage_tracker.values())
    per_wallet_cost = llm.get_session_usage()["estimated_cost_usd"] - cost_before

    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "data_quality": {
            "total_trades": wallet_doc.get("metrics", {}).get("activity", {}).get("total_trades", 0),
            "resolved_trades": wallet_doc.get("metrics", {}).get("performance", {}).get("total_resolved", 0),
            "trading_span_days": wallet_doc.get("metrics", {}).get("activity", {}).get("trading_span_days", 0),
        },
        "stages": {
            "behavior": stage1_result,
            "financial": stage2_result,
            "sectors": stage3_result,
            "verdict": stage4_result,
            "contradictions": stage5_result,
        },
        "token_usage": {
            **usage_tracker,
            "total_input": total_input,
            "total_output": total_output,
            "estimated_cost_usd": per_wallet_cost,
        },
    }

    # ─── Summary Log ──────────────────────────────────────────────────────
    verdict = stage4_result.get("copyable", "UNKNOWN")
    viability = stage4_result.get("scores", {}).get("copy_viability", {}).get("value", "?")
    reliability = stage5_result.get("reliability_rating", "?")
    contradictions = len(stage5_result.get("contradictions", []))

    logger.info(
        f"\n{GREEN}{BOLD}"
        f"{'='*60}\n"
        f"  PIPELINE COMPLETE: {wallet_address}\n"
        f"  Verdict: {verdict} | Viability: {viability}/10\n"
        f"  Reliability: {reliability} | Contradictions: {contradictions}\n"
        f"  Tokens: {total_input}in + {total_output}out\n"
        f"  Cost: ${per_wallet_cost:.4f}\n"
        f"{'='*60}{RESET}"
    )

    return report
