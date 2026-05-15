"""
Stage 4 — Final Verdict prompt.

Model: Claude Sonnet 4
Purpose: Synthesize stages 1-3 into a definitive copyability verdict.
         Starts from NO and requires explicit evidence to upgrade.
"""

import json


def build_prompt(
    stage1_result: dict,
    stage2_result: dict,
    stage3_result: dict,
) -> str:
    """
    Build the Stage 4 user prompt from prior stage outputs.

    Input: JSON summaries from stages 1, 2, and 3 ONLY — no raw wallet data.
    """
    data_payload = {
        "stage1_behavior_fingerprint": stage1_result,
        "stage2_financial_reality_check": stage2_result,
        "stage3_sector_analysis": stage3_result,
    }

    data_json = json.dumps(data_payload, default=str, indent=2)

    return f"""You are rendering the final copyability verdict for a Polymarket wallet.

## CRITICAL INSTRUCTION
Evaluate the evidence from stages 1-3 and arrive at an EVIDENCE-BASED conclusion.
- copyable = "YES" if the evidence clearly supports profitable script-based copying.
- copyable = "CONDITIONAL" if copying could work under specific conditions you must enumerate.
- copyable = "NO" if the evidence clearly shows copying would be unprofitable.
Do NOT pre-assume any outcome. Let the data drive the verdict. Cite specific metrics for every claim.

## INPUT DATA (Stage 1-3 Results)
{data_json}

## SAMPLE SIZE RULE (MANDATORY)
Check Stage 2's `statistical_sufficiency` fields: `sufficient` and `confidence`.
- If confidence = "unreliable" (total_resolved < 20):
  - Cap consistency, edge_quality, copy_viability, and skill_vs_fluke scores at **2/10 maximum**.
  - You MUST set copyable = "NO".
  - Add "Statistically insufficient data" to red_flags.
- If confidence = "low" (total_resolved 20-49):
  - Cap scores at **4/10 maximum**.
  - You may set copyable = "CONDITIONAL" if the copier EV is strongly positive and other signals align.
  - Add "Low statistical confidence" to red_flags.
- If confidence = "moderate" (total_resolved 50-99):
  - Cap scores at **6/10 maximum**.
  - Normal upgrade rules apply.
- If confidence = "good" or "high" (total_resolved >= 100):
  - No score cap. Full range 1-10 available.
- The insider_likelihood score always uses its full range (1-10) regardless of sample size.

## ALGORITHMIC TRADER NUANCE (SCRIPT-BASED COPYING)
The copier is an AUTOMATED SCRIPT, not a human. The script can:
- Detect a new on-chain trade within ~5-10 seconds
- Execute a matching copy trade within ~5-10 seconds
- Total latency: ~10-20 seconds from target trade to copy trade

Therefore, evaluate copyability against this 10-20 second window:
- Check Stage 1's `algorithmic_type`:
  - "tool_assisted_human" or "slow_bot": Almost certainly copyable by script (trades are minutes/hours apart).
  - "fast_bot": Potentially copyable if avg_price_delta_at_copy < 0.05 (price hasn't moved much in the copy window).
  - "hft_arbitrage": Only uncopyable if the edge is consumed within sub-second timeframes AND edge_erosion > 80%.
- A bot trading every 6 seconds is STILL potentially copyable by a script if the MARKET doesn't move significantly in those seconds (check avg_price_delta_at_copy and avg_slippage_est).
- The key question is NOT "how fast does the bot trade?" but "how much edge is left after 10-20 seconds?"
- Use avg_edge_erosion from copy_simulation as the primary metric. If edge_erosion < 50%, the script can likely capture enough profit.

## DECISION FRAMEWORK

To upgrade from NO to CONDITIONAL, ALL of the following must be true:
1. Copier EV from Stage 2 is positive AND `copier_ev.contradicts_simulation` is false
2. Statistical confidence is at least "low" (total_resolved >= 20)
3. No critical red flags (e.g., insider trading, edge_erosion > 80% with hft_arbitrage type)
4. At least one sector shows positive edge in copy simulation with > 5 trades, OR sector data is INSUFFICIENT_DATA (don't penalize for missing sector data)

To upgrade from CONDITIONAL to YES, additionally:
1. Win rate trend is stable or improving
2. Copy simulation shows consistent positive results across samples
3. Statistical confidence is at least "moderate" (total_resolved >= 50)
4. Edge erosion is manageable (< 50% of original edge)

## SCORING CRITERIA (1-10 scale)
- **consistency**: How stable are returns over time? (use win_rate_trend, monthly_roi_std)
- **edge_quality**: How real and sustainable is the edge? (use copier_ev, statistical sufficiency)
- **copy_viability**: Can this actually be copied profitably? (use copy_sim, edge erosion, timing)
- **skill_vs_fluke**: Is this skill or luck? (use resolved count, brier score, consistency)
- **insider_likelihood**: How likely is insider info? (use stage 1 assessment)

## REQUIRED OUTPUT SCHEMA (JSON only)

{{
  "copyable": "NO | YES | CONDITIONAL",
  "conditions": ["string — required condition", ...],
  "opportunity_window_seconds": number,  // max seconds the copy script has before edge is lost
  "opportunity_window_reasoning": "string — explain if our 10-20s script latency fits within this window",
  "sectors_to_follow": ["string", ...],
  "sectors_to_ignore": ["string", ...],
  "trader_profile": "string — exactly 3 sentences, factual only, no speculation",
  "scores": {{
    "consistency": {{"value": number (1-10), "justification": "string"}},
    "edge_quality": {{"value": number (1-10), "justification": "string"}},
    "copy_viability": {{"value": number (1-10), "justification": "string"}},
    "skill_vs_fluke": {{"value": number (1-10), "justification": "string"}},
    "insider_likelihood": {{"value": number (1-10), "justification": "string"}}
  }},
  "red_flags": ["string — specific red flag", ...],
  "data_gaps": ["string — what additional data would materially change this assessment", ...],
  "recommendation": "string — one paragraph, actionable, specific"
}}"""
