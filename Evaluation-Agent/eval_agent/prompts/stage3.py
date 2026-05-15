"""
Stage 3 — Sector Analysis prompt.

Model: Gemini 2.5 Flash
Purpose: Re-classify markets independently, compare against stored classification,
         identify best/worst sectors to copy.
"""

import json


def build_prompt(compressed_doc: dict) -> str:
    """
    Build the Stage 3 user prompt from the compressed wallet document.

    Input data slices:
    - data_quality_notes
    - Unique market titles list
    - metrics.sectors (stored classification)
    - metrics.copy_simulation.samples
    """
    metrics = compressed_doc.get("metrics", {})
    market_titles = compressed_doc.get("market_titles", [])

    data_payload = {
        "data_quality_notes": compressed_doc.get("data_quality_notes", []),
        "market_titles": market_titles[:50],  # Cap at 50 to avoid token bomb
        "total_unique_markets": len(market_titles),
        "stored_sectors": metrics.get("sectors", {}),
        "copy_simulation_samples": metrics.get("copy_simulation", {}).get("samples", []),
    }

    data_json = json.dumps(data_payload, default=str, indent=2)

    # Note for truncation
    truncation_note = ""
    if len(market_titles) > 50:
        truncation_note = f"\n**NOTE:** This trader traded {len(market_titles)} unique markets. Only the first 50 titles are shown. Summarize the remaining {len(market_titles) - 50} markets by pattern (e.g., '~80 additional sports betting markets').\n"

    return f"""Perform an independent sector analysis of this Polymarket trader's market exposure.

## INPUT DATA
{data_json}
{truncation_note}
## INSTRUCTIONS

### 0. Data Quality Acknowledgment
Review `data_quality_notes`. If the sample size is small:
- Do NOT claim a trader has "edge" in a sector based on < 5 trades in that sector.
- Use "INSUFFICIENT_DATA" for win rates and edge estimates in sectors with < 5 trades.
- Do NOT recommend a "best sector to copy" if no sector has > 5 trades with resolved outcomes.

### Step 1: Independent Classification (DO THIS FIRST)
Re-classify each market title into a sector category based on its content.
Use categories like: Politics, Crypto, Sports, Entertainment, Science/Tech, Economics/Finance, Geopolitics, Weather, Legal, Other.
Do NOT look at the stored classification while doing this step.
If there are more than 50 markets, classify the ones shown and summarize the rest by pattern.

### Step 2: Compare Against Stored Classification
After your independent classification, compare it against the stored_sectors data.
Flag any mismatches where your classification differs from the system's.

### Step 3: Per-Sector Analysis
For each actual sector found, provide:
- Number of trades in that sector
- Estimated edge (does the trader have alpha in this sector?) — use "INSUFFICIENT_DATA" if < 5 trades
- Win rate if available from stored data — use "INSUFFICIENT_DATA" if < 5 resolved trades in sector
- Reasoning for your edge assessment

### Step 4: Copy Recommendations
Based on the copy simulation samples and sector performance:
- Which sector is BEST to copy and why (or "INSUFFICIENT_DATA" if no sector has enough trades)
- Which sector is WORST to copy and why (or "INSUFFICIENT_DATA" if not determinable)
- Consider edge erosion per sector if visible in the samples

### Step 5: Market Efficiency Assessment
For each major sector, assess how efficient those markets are:
- Rate each sector's market efficiency as high, medium, low, or INSUFFICIENT_DATA
- Base this on observable factors: liquidity, number of participants, speed of price discovery
- Do NOT pre-judge whether efficiency is good or bad for copying — simply report the efficiency level factually

## REQUIRED OUTPUT SCHEMA (JSON only)

{{
  "reclassified_markets": {{"market_title": "your_sector_classification", ...}},
  "classification_mismatches": [
    {{"market_title": "string", "stored_sector": "string", "your_sector": "string", "reasoning": "string — max 10 words"}}
  ],
  "sector_analysis": {{
    "sector_name": {{
      "trade_count": number,
      "estimated_edge": number or "INSUFFICIENT_DATA",
      "win_rate": number or "INSUFFICIENT_DATA",
      "reasoning": "string"
    }}
  }},
  "best_sector_to_copy": {{
    "sector": "string or INSUFFICIENT_DATA",
    "justification": "string"
  }},
  "worst_sector_to_copy": {{
    "sector": "string or INSUFFICIENT_DATA",
    "justification": "string"
  }},
  "market_efficiency": {{
    "sector_name": {{
      "efficiency_rating": "high | medium | low | INSUFFICIENT_DATA",
      "reasoning": "string"
    }}
  }},
  "overall_sector_diversity": "string — how concentrated or diversified is this trader"
}}"""
