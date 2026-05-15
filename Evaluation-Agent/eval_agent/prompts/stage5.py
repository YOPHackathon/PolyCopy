"""
Stage 5 — Contradiction Check prompt.

Model: Gemini 2.5 Flash
Purpose: Find internal logical inconsistencies between the verdict and source metrics.
         This stage's ONLY job is to find conflicts — not to agree or validate.
"""

import json


def build_prompt(
    stage4_result: dict,
    compressed_metrics: dict,
) -> str:
    """
    Build the Stage 5 user prompt.
    """
    # Extract data_quality_notes from the metrics if present, or derive them
    total_resolved = compressed_metrics.get("performance", {}).get("total_resolved", 0)
    copy_sim = compressed_metrics.get("copy_simulation", {})
    wallet_pnl = copy_sim.get("wallet_total_pnl", 0)
    copy_pnl = copy_sim.get("copy_total_pnl", 0)

    derived_notes = []
    if total_resolved < 20:
        derived_notes.append(f"Small sample: only {total_resolved} resolved trades. Financial metrics are statistically unreliable.")
    if copy_pnl < -10 and wallet_pnl > 0 and wallet_pnl < 1:
        derived_notes.append(f"Possible simulation bug: wallet profit is ${wallet_pnl:.2f} but copy loss is ${copy_pnl:.2f}. This ratio is suspicious.")

    data_payload = {
        "verdict": stage4_result,
        "source_metrics": compressed_metrics,
        "data_quality_notes": derived_notes,
    }

    data_json = json.dumps(data_payload, default=str, indent=2)

    return f"""You are a contradiction detector. Your ONLY job is to find conflicts between the verdict and the source metrics.

## CRITICAL RULES
- Do NOT summarize the verdict
- Do NOT agree with any part of the verdict
- Do NOT validate conclusions
- ONLY output contradictions you find
- If you find zero contradictions, return an empty contradictions array
- Review `data_quality_notes` — these flag known data issues that the verdict may have ignored

## INPUT DATA
{data_json}

## WHAT TO CHECK

For every claim in the verdict, verify it against the source metrics:

1. **Math Hallucinations:** Does the verdict mention losses (like -$196) that are mathematically impossible given the trade volume or profit ($0.42)? Flag any "Impossible Math" as a severe contradiction.
2. **Sample Size Overconfidence:** Does the verdict use words like "Definitive", "Consistent", or "Proven" for a wallet with < 50 resolved trades? Check score caps:
   - total_resolved < 20: scores must be <= 2/10
   - total_resolved 20-49: scores must be <= 4/10
   - total_resolved 50-99: scores must be <= 6/10
   - total_resolved >= 100: no cap
   Flag any scores that exceed these caps as contradictions.
3. **Execution Paradox:** Does it claim "Positive EV" while also stating the Copy Simulation shows a near-total loss?
4. **Sector Illusion:** Does it recommend a "Best Sector" that has only 1 or 2 trades in it?
5. **Score justifications**: Do the scores (1-10) match the underlying data?
   - e.g., consistency score of 8 but win_rate_std is high or trades < 10 = contradiction
6. **Copyable status**: Does the YES/NO/CONDITIONAL match the evidence?
   - e.g., copyable=YES but edge erosion > 50% = contradiction
   - e.g., copyable=NO but copier_ev is positive AND edge_erosion < 50% AND statistical confidence >= "moderate" = contradiction (may be a false negative)
   - e.g., copyable=NO but algorithmic_type is "slow_bot" or "tool_assisted_human" with low edge erosion = contradiction
7. **Numerical accuracy**: Cross-check any specific values mentioned against source metrics.
8. **Drawdown nonsense:** Does it claim "0% drawdown" as a positive signal when based on < 20 resolved trades?
9. **Semantic Pedantry:** Do NOT flag understatements as contradictions (e.g., if the verdict says "profit is low" but the data shows a massive loss, that is not a contradiction, just weak phrasing). Only flag factual opposites.
10. **Derived Metrics Exception:** The metric `max_drawdown_300` is calculated during Stage 2 and will NOT exist in the raw source_metrics. Do NOT flag it as a hallucination.

## RELIABILITY RATING
- "high": Zero contradictions found, all claims are supported by data
- "medium": 1-2 minor contradictions that don't change the overall conclusion
- "low": 3+ contradictions OR any contradiction that would change the copyable verdict

## REQUIRED OUTPUT SCHEMA (JSON only)

{{
  "contradictions": [
    {{
      "claim": "string — the exact claim from the verdict",
      "source_metric": "string — the metric name that contradicts it",
      "source_value": "string — the actual value from source data",
      "conflict": "string — why this is a contradiction",
      "severity": "high | medium | low"
    }}
  ],
  "reliability_rating": "high | medium | low",
  "requires_human_review": boolean,
  "review_reason": "string — why human review is needed, or empty string if not needed"
}}"""
