"""
Stage 1 — Behavior Fingerprinting prompt.

Model: Gemini 2.5 Pro
Purpose: Identify whether the trader is algorithmic or human, classify strategy,
         assess insider likelihood, and provide a preliminary copyability signal.
"""

import json


def build_prompt(compressed_doc: dict) -> str:
    """
    Build the Stage 1 user prompt from the compressed wallet document.

    Input data slices:
    - data_quality_notes
    - metrics.activity
    - metrics.style
    - metrics.copy_simulation (summary, not samples)
    - Full compressed trade history (first/last 50 trades)
    """
    # Extract relevant slices
    metrics = compressed_doc.get("metrics", {})
    data_payload = {
        "wallet_address": compressed_doc.get("wallet_address", ""),
        "data_quality_notes": compressed_doc.get("data_quality_notes", []),
        "activity": metrics.get("activity", {}),
        "style": metrics.get("style", {}),
        "copy_simulation_summary": {
            k: v for k, v in metrics.get("copy_simulation", {}).items()
            if k != "samples"
        },
        "trades": compressed_doc.get("trades", []),
        "trade_count_original": compressed_doc.get("trade_count_original", 0),
        "trade_count_compressed": compressed_doc.get("trade_count_compressed", 0),
    }

    data_json = json.dumps(data_payload, default=str, indent=2)

    return f"""Analyze this Polymarket trader's behavior to fingerprint their trading style and assess copyability.

## INPUT DATA
{data_json}

## INSTRUCTIONS

You receive pre-computed activity and style metrics AND raw trade history. You must:

### 0. Data Quality Acknowledgment
Review `data_quality_notes`. If they mention simulation errors or small sample sizes, temper any conclusions that rely on copy_simulation_summary or performance data accordingly.

### 1. Independent Pattern Inference
Analyze the raw trade history independently FIRST. Look for:
   - Timing patterns (intervals between trades, time-of-day clustering)
   - Position sizing patterns (fixed size, scaling, Kelly-like)
   - Market selection patterns (sector concentration, diversification)
   - Entry price patterns (buying at specific probability ranges)
   - Reaction speed (how quickly after market opens or before close)

### 2. Cross-Validation
Compare your independently inferred patterns against the pre-computed metrics. Flag any discrepancies where your observations differ from the provided metrics.

### 3. Algorithmic vs Human Assessment
Determine if this is a bot or human trader. Cite at minimum 5 specific data points (metric_name: value) as evidence.

**IMPORTANT on bot_confidence:**
- A value of 95-99 means "extremely likely algorithmic based on multiple converging signals."
- A value of 100 means "mathematical proof — e.g., physically impossible for a human." Reserve this ONLY for cases like trades on different exchanges within the same millisecond.
- Timestamps with 0-second gaps could also mean API batching, fill grouping, or second-level timestamp granularity. These alone are NOT proof of a bot — they are strong evidence, not definitive proof.

**CRITICAL: Classify the TYPE of algorithmic behavior:**
- "tool_assisted_human": Uses limit orders, DCA scripts, or simple alerts. Trades are spaced minutes/hours apart.
- "slow_bot": Automated, trades on longer timeframes (>60s between trades).
- "fast_bot": High-frequency, sub-minute execution.
- "hft_arbitrage": Sub-second execution, market-making or arbitrage.
Report this classification in `algorithmic_type` in your output. Do NOT assess copyability here — that is a downstream stage's job.

### 4. Strategy Classification
Classify the trading strategy (e.g., momentum, contrarian, value, arbitrage, market-making, event-driven, etc.)

### 5. Copyability Assessment (SCRIPT-BASED)
This wallet will be copied by an AUTOMATED SCRIPT, not a human. The copy script:
- Monitors the blockchain for new trades from the target wallet
- Detects a new position within ~5-10 seconds of on-chain confirmation
- Executes a matching trade within ~5-10 seconds of detection
- Total latency from target trade to copy trade: ~10-20 seconds

Based on this, assess whether the SCRIPT can profitably copy this wallet:
   - At the script's 10-20 second latency, how much does the market price move? (use avg_price_delta_at_copy as a proxy, but note the actual delta for a script would be SMALLER than this metric suggests)
   - Does the trader's edge survive a 10-20 second delay? (check edge erosion)
   - Is the market liquid enough for a second order to fill without excessive slippage?
   - How consistent are the trader's patterns? (can the script predict market/direction?)

### 6. Insider Information Likelihood
Score 0-100 with detailed reasoning. Calibration guide:
- 0-10: Normal trading patterns, no suspicious timing or accuracy
- 20-40: Some suspicious patterns (e.g., consistently entering before major price moves, unusually high accuracy on low-probability events)
- 50-70: Strong circumstantial evidence (e.g., perfect timing on multiple surprise outcomes, trades only on events with non-public information advantage)
- 80-100: Near-certain insider activity (e.g., large positions taken minutes before surprise announcements, statistically impossible accuracy across many events)

## REQUIRED OUTPUT SCHEMA (JSON only)

{{
  "is_algorithmic": boolean,
  "evidence": ["metric_name: value — interpretation", ...],  // minimum 5 items
  "inferred_patterns": ["pattern observed from raw trades", ...],  // your independent analysis
  "metric_discrepancies": ["discrepancy description", ...],  // empty array if none
  "bot_confidence": number (0-99 for probabilistic, 100 ONLY for mathematical proof),
  "algorithmic_type": "tool_assisted_human | slow_bot | fast_bot | hft_arbitrage",
  "strategy_classification": "string",
  "strategy_reasoning": "string",
  "copyability_assessment": "string — preliminary signal on whether this account can be profitably copied",
  "copyability_concerns": ["specific concern", ...],
  "insider_likelihood": number (0-100),
  "insider_reasoning": "string",
  "market_impact_pattern": "string — does price move before or after entry",
  "trader_profile": "string — exactly 3 sentences, factual only, no speculation"
}}"""
