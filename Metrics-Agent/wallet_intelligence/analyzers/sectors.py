"""
Sector analyzer — LLM-based sector classification + alpha zone detection.
Uses OpenRouter API to cluster market/event titles into trading sectors.
Falls back to keyword-based classification if no API key is available.
"""

from __future__ import annotations

import logging
import json
from collections import defaultdict

import numpy as np
from openai import OpenAI

from wallet_intelligence.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, LLM_MODEL, ROLLING_WINRATE_WINDOW
from wallet_intelligence.models.report import TradeRecord, MarketRecord
from wallet_intelligence.analyzers.performance import compute_trade_pnl

logger = logging.getLogger(__name__)


def analyze_sectors(
    resolved: list[TradeRecord],
    markets: dict[str, MarketRecord],
    overall_roi: float,
) -> dict:
    """
    Analyze trading performance by sector/category.
    Uses GPT to cluster market titles into sectors.
    """
    if not resolved:
        return {"error": "No resolved trades to analyze"}

    # Step 1: Collect unique event/market titles
    titles = set()
    for trade in resolved:
        title = trade.title if trade.title else (markets.get(trade.condition_id).event_title if markets.get(trade.condition_id) else "")
        if title:
            titles.add(title)

    if not titles:
        return {"error": "No market titles available for classification"}

    # Step 2: Classify titles into sectors
    title_to_sector = _classify_sectors(list(titles))

    # Step 3: Group trades by sector and compute metrics
    sector_data: dict[str, dict] = defaultdict(
        lambda: {"trades": [], "pnls": [], "cost_basis": 0.0}
    )

    total_volume = 0.0
    for trade in resolved:
        title = trade.title if trade.title else (markets.get(trade.condition_id).event_title if markets.get(trade.condition_id) else "")
        sector = title_to_sector.get(title, "Other")

        pnl = compute_trade_pnl(trade)
        sector_data[sector]["trades"].append(trade)
        sector_data[sector]["pnls"].append(pnl)
        sector_data[sector]["cost_basis"] += trade.cost_basis
        total_volume += trade.cost_basis

    # Step 4: Compute per-sector metrics
    sectors_result = {}
    alpha_zones = []
    blind_spots = []

    for sector_name, data in sector_data.items():
        n_bets = len(data["trades"])
        pnls = data["pnls"]
        cost = data["cost_basis"]
        wins = [p for p in pnls if p > 0]

        roi = sum(pnls) / cost if cost > 0 else 0.0
        allocation_pct = cost / total_volume if total_volume > 0 else 0.0
        win_rate_mean = len(wins) / n_bets if n_bets > 0 else 0.0

        # Rolling win rate std within sector
        win_rate_std = None
        if n_bets >= ROLLING_WINRATE_WINDOW:
            win_flags = [1 if p > 0 else 0 for p in pnls]
            rolling = []
            for i in range(len(win_flags) - ROLLING_WINRATE_WINDOW + 1):
                window = win_flags[i : i + ROLLING_WINRATE_WINDOW]
                rolling.append(sum(window) / len(window))
            win_rate_std = float(np.std(rolling))

        sector_info = {
            "n_bets": n_bets,
            "roi": round(roi, 6),
            "total_pnl_usd": round(sum(pnls), 2),
            "total_volume_usd": round(cost, 2),
            "allocation_pct": round(allocation_pct, 4),
            "win_rate_mean": round(win_rate_mean, 4),
            "win_rate_std": round(win_rate_std, 4) if win_rate_std is not None else None,
        }
        sectors_result[sector_name] = sector_info

        # Alpha zones: sector ROI > 1.3x overall AND n_bets >= 5
        if roi > overall_roi * 1.3 and n_bets >= 5:
            alpha_zones.append({
                "sector": sector_name,
                "roi": round(roi, 6),
                "n_bets": n_bets,
                "roi_vs_overall": round(roi / overall_roi if overall_roi != 0 else 0, 2),
            })

        # Blind spots: negative ROI AND > 10% allocation
        if roi < 0 and allocation_pct > 0.10:
            blind_spots.append({
                "sector": sector_name,
                "roi": round(roi, 6),
                "allocation_pct": round(allocation_pct, 4),
                "n_bets": n_bets,
                "total_loss_usd": round(sum(pnls), 2),
            })

    return {
        "sectors": sectors_result,
        "alpha_zones": alpha_zones,
        "blind_spots": blind_spots,
        "n_sectors": len(sectors_result),
        "classification_method": "llm" if OPENROUTER_API_KEY else "keyword",
    }


def _classify_sectors(titles: list[str]) -> dict[str, str]:
    """
    Classify event/market titles into sectors.
    Uses OpenRouter LLM if API key is available, otherwise keyword fallback.
    """
    if OPENROUTER_API_KEY:
        return _classify_with_llm(titles)
    else:
        return _classify_with_keywords(titles)


def _classify_with_llm(titles: list[str]) -> dict[str, str]:
    """
    Use LLM via OpenRouter to cluster event titles into meaningful trading sectors.
    """
    try:
        client = OpenAI(
            api_key=OPENROUTER_API_KEY,
            base_url=OPENROUTER_BASE_URL,
        )

        # Batch titles to avoid token limits
        batch_size = 50
        all_mappings = {}

        for i in range(0, len(titles), batch_size):
            batch = titles[i : i + batch_size]
            titles_text = "\n".join(f"- {t}" for t in batch)

            response = client.chat.completions.create(
                model=LLM_MODEL,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a classification engine for prediction market events. "
                            "Given a list of event/market titles, classify each into a sector. "
                            "Use broad, consistent sectors like: "
                            "Politics, Sports, Crypto, Economics, Entertainment, Technology, "
                            "Geopolitics, Science, Legal, Culture, Weather, Finance, Other. "
                            "You can also create more specific sub-sectors if there are enough "
                            "markets (e.g., 'US Politics', 'NBA', 'Bitcoin'). "
                            "Return a JSON object mapping each title to its sector. "
                            "Example: {\"Will Trump win 2024?\": \"US Politics\", "
                            "\"Bitcoin above 100k?\": \"Crypto\"}"
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Classify these event titles into sectors:\n\n{titles_text}",
                    },
                ],
            )

            content = response.choices[0].message.content
            batch_mapping = json.loads(content)
            all_mappings.update(batch_mapping)

        logger.info(
            f"GPT classified {len(all_mappings)} titles into "
            f"{len(set(all_mappings.values()))} sectors"
        )
        return all_mappings

    except Exception as e:
        logger.error(f"LLM classification failed: {e}, falling back to keywords")
        return _classify_with_keywords(titles)


def _classify_with_keywords(titles: list[str]) -> dict[str, str]:
    """
    Fallback keyword-based sector classification.
    """
    keyword_map = {
        "Crypto": [
            "bitcoin", "btc", "ethereum", "eth", "crypto", "solana", "sol",
            "token", "defi", "nft", "blockchain", "doge", "memecoin",
        ],
        "US Politics": [
            "trump", "biden", "president", "congress", "senate", "election",
            "republican", "democrat", "white house", "governor",
        ],
        "Geopolitics": [
            "war", "invasion", "china", "russia", "ukraine", "taiwan",
            "nato", "sanctions", "missile", "military",
        ],
        "Sports": [
            "nba", "nfl", "nhl", "mlb", "soccer", "football", "basketball",
            "stanley cup", "super bowl", "world cup", "championship",
            "finals", "playoffs", "game", "match",
        ],
        "Economics": [
            "fed", "interest rate", "inflation", "gdp", "recession",
            "unemployment", "cpi", "treasury", "tariff",
        ],
        "Entertainment": [
            "album", "movie", "oscar", "grammy", "gta", "game release",
            "celebrity", "music", "film", "rihanna", "drake",
        ],
        "Technology": [
            "ai", "gpt", "openai", "google", "apple", "tesla", "spacex",
            "launch", "chip", "semiconductor",
        ],
        "Legal": [
            "trial", "court", "sentenced", "verdict", "lawsuit", "prison",
            "indicted", "weinstein",
        ],
        "Weather": [
            "hurricane", "earthquake", "tornado", "weather", "climate",
            "temperature",
        ],
    }

    result = {}
    for title in titles:
        lower = title.lower()
        classified = False
        for sector, keywords in keyword_map.items():
            if any(kw in lower for kw in keywords):
                result[title] = sector
                classified = True
                break
        if not classified:
            result[title] = "Other"

    return result
