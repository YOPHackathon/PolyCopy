"""
Stage 2 — Financial Reality Check prompt.

Model: Gemini 2.5 Pro
Purpose: Verify the financial viability of copying this wallet with hard math.
         Uses both pre-computed metrics AND raw trade history for cross-validation.
"""

import json


def build_prompt(compressed_doc: dict) -> str:
    """
    Build the Stage 2 user prompt from the compressed wallet document.

    Input data slices:
    - data_quality_notes
    - metrics.performance
    - metrics.sizing
    - metrics.consistency
    - metrics.copy_simulation (full, including samples)
    - Full compressed trade history (first/last 50 trades)
    """
    metrics = compressed_doc.get("metrics", {})
    data_payload = {
        "wallet_address": compressed_doc.get("wallet_address", ""),
        "data_quality_notes": compressed_doc.get("data_quality_notes", []),
        "performance": metrics.get("performance", {}),
        "sizing": metrics.get("sizing", {}),
        "consistency": metrics.get("consistency", {}),
        "copy_simulation": metrics.get("copy_simulation", {}),
        "trades": compressed_doc.get("trades", []),
        "trade_count_original": compressed_doc.get("trade_count_original", 0),
    }

    data_json = json.dumps(data_payload, default=str, indent=2)

    return f"""Perform a rigorous financial reality check on this Polymarket wallet to determine if copying it would be profitable.

## INPUT DATA
{data_json}

## INSTRUCTIONS

You must use BOTH the pre-computed metrics AND the raw trade history. Cross-validate calculations where possible.

### 0. Data Quality Acknowledgment
Review the `data_quality_notes`. If they mention a small sample size or simulation errors, you MUST mention this in every section of your output.
- Distrust ROI, Win Rate, and EV if the resolved trade count is < 20 trades.
- Flag any "Impossible Math" (e.g. losing $200 on a $1 profit wallet) as a probable system error — do NOT treat the numbers as valid.
- If copy simulation has fewer than 5 samples, state "INSUFFICIENT_SAMPLES" for consistency checks instead of attempting statistics on tiny samples.

### 1. Adjusted ROI After Copy Price Delta
Calculate the ROI a copier would actually achieve after accounting for the average price delta at copy time.
- Show the formula
- Substitute each variable with the actual value from the data
- Show the final result
- If total_resolved < 20, prefix the result with "UNRELIABLE: "

### 2. Copier Expected Value (EV)
Use this EXACT formula — do not simplify or summarize:

```
copier_ev = (win_rate × avg_win_usd × (1 - avg_price_delta_at_copy)) - (loss_rate × avg_loss_usd)
```

Where:
- win_rate = metrics.performance.win_rate_mean
- avg_win_usd = metrics.performance.avg_win_usd
- avg_price_delta_at_copy = metrics.copy_simulation.avg_price_delta_at_copy
- loss_rate = 1 - win_rate
- avg_loss_usd = metrics.performance.avg_loss_usd

Show EVERY variable substituted with its actual value, then compute the result.
If the result contradicts the copy simulation PnL (e.g., positive EV but copy_total_pnl is massively negative), explicitly flag the contradiction.

**IMPORTANT CAVEAT:** The `avg_price_delta_at_copy` from the copy simulation may overestimate edge erosion because the simulation likely assumes slower execution than our actual copy script (which operates in ~10-20 seconds). Note this caveat in your interpretation — the real copier EV could be HIGHER than calculated.

### 3. Statistical Sufficiency
- Report the total_resolved count
- Use this TIERED confidence system:
  - total_resolved < 20: sufficient = false, confidence = "unreliable" — "All financial metrics in this report are statistically unreliable."
  - total_resolved 20-49: sufficient = false, confidence = "low" — "Metrics are directional indicators only, not statistically robust."
  - total_resolved 50-99: sufficient = true, confidence = "moderate" — "Sufficient for preliminary assessment, not definitive."
  - total_resolved 100-499: sufficient = true, confidence = "good" — "Sufficient for reliable assessment."
  - total_resolved >= 500: sufficient = true, confidence = "high" — "Statistically robust at p<0.05."
- Explain what this means for the reliability of the wallet's track record

### 4. Max Drawdown Risk for a $300 Copy Wallet
- Using drawdown_max_pct, calculate the dollar drawdown on a $300 wallet
- Assess whether this is survivable for a retail copier
- If drawdown is 0% based on < 20 resolved trades, state: "0% drawdown is meaningless with this sample size, not a real risk assessment."

### 5. Win Rate Trend
- Report the win_rate_trend classification, slope, r_squared, and p_value
- Verify this against the raw trade history — are recent trades performing better or worse?
- Look at the trades from the beginning vs end of the compressed history
- If consistency data shows an error or insufficient trades, use "INSUFFICIENT_DATA" for all trend fields

### 6. Copy Simulation Consistency Check
- Examine all copy simulation samples
- If there are fewer than 5 samples, state "INSUFFICIENT_SAMPLES" and skip detailed consistency analysis
- Otherwise, check for internal consistency: does copy_win_rate align with sample outcomes?
- Does avg_edge_erosion match what you see in individual samples?
- Flag any specific broken or suspicious samples (e.g., copy loss >> wallet profit per trade)

## REQUIRED OUTPUT SCHEMA (JSON only)

{{
  "adjusted_roi": {{
    "formula": "string — the formula used",
    "values": {{"variable_name": "actual_value", ...}},
    "result": number,
    "reliable": boolean
  }},
  "copier_ev": {{
    "formula": "copier_ev = (win_rate × avg_win_usd × (1 - avg_price_delta_at_copy)) - (loss_rate × avg_loss_usd)",
    "substituted": "string — formula with all values substituted",
    "result": number,
    "contradicts_simulation": boolean,
    "interpretation": "string — max 10 words"
  }},
  "statistical_sufficiency": {{
    "total_resolved": number,
    "sufficient": boolean,
    "confidence": "unreliable | low | moderate | good | high",
    "explanation": "string — max 10 words"
  }},
  "max_drawdown_300": {{
    "drawdown_pct": number,
    "dollar_value": number,
    "survivable": boolean,
    "explanation": "string — max 10 words"
  }},
  "win_rate_trend": {{
    "direction": "string — improving/declining/flat/INSUFFICIENT_DATA",
    "slope": number or "INSUFFICIENT_DATA",
    "r_squared": number or "INSUFFICIENT_DATA",
    "p_value": number or "INSUFFICIENT_DATA",
    "trade_history_verification": "string — max 10 words",
    "evidence": "string — max 10 words"
  }},
  "copy_sim_consistency": {{
    "consistent": boolean,
    "expected_win_rate": number or "INSUFFICIENT_SAMPLES",
    "actual_sample_win_rate": number or "INSUFFICIENT_SAMPLES",
    "expected_avg_erosion": number or "INSUFFICIENT_SAMPLES",
    "actual_avg_erosion": number or "INSUFFICIENT_SAMPLES",
    "issues": ["string — max 5 words per issue", ...],
    "suspicious_samples": ["string — max 10 words per sample", ...]
  }}
}}"""
