"""
Sizing analyzer — position sizing patterns, bet size distribution, trends.
Pure function: data in, dict out. No I/O.
"""

from __future__ import annotations

import logging

import numpy as np

from wallet_intelligence.config import SIZE_BUCKET_SMALL, SIZE_BUCKET_MEDIUM
from wallet_intelligence.models.report import TradeRecord
from wallet_intelligence.analyzers.performance import compute_trade_pnl

logger = logging.getLogger(__name__)


def analyze_sizing(trades: list[TradeRecord], resolved: list[TradeRecord] | None = None) -> dict:
    """
    Analyze position sizing patterns using ALL trades (not just resolved).
    Optionally uses resolved trades for win-rate-by-size analysis.
    """
    if not trades:
        return {"error": "No trades to analyze"}

    cost_bases = [t.cost_basis for t in trades]
    arr = np.array(cost_bases)

    avg_position_usd = float(np.mean(arr))
    median_bet_size_usd = float(np.median(arr))
    position_size_variance = (
        float(np.std(arr) / np.mean(arr)) if np.mean(arr) > 0 else 0.0
    )
    largest_single_bet_usd = float(np.max(arr))
    smallest_single_bet_usd = float(np.min(arr))
    total_volume_usd = float(np.sum(arr))

    # ─── Bet Size Trend ─────────────────────────────────────────────────

    sorted_trades = sorted(trades, key=lambda t: t.timestamp)
    n = len(sorted_trades)

    if n >= 4:
        first_half = [t.cost_basis for t in sorted_trades[: n // 2]]
        second_half = [t.cost_basis for t in sorted_trades[n // 2 :]]
        first_avg = np.mean(first_half)
        second_avg = np.mean(second_half)

        ratio = second_avg / first_avg if first_avg > 0 else 1.0
        if ratio > 1.15:
            bet_size_trend = "increasing"
        elif ratio < 0.85:
            bet_size_trend = "decreasing"
        else:
            bet_size_trend = "stable"

        bet_size_trend_details = {
            "classification": bet_size_trend,
            "first_half_avg_usd": round(float(first_avg), 2),
            "second_half_avg_usd": round(float(second_avg), 2),
            "ratio": round(float(ratio), 4),
        }
    else:
        bet_size_trend_details = {"classification": "insufficient_data"}

    # ─── Win Rate by Size Bucket ────────────────────────────────────────

    pct_bets_won_by_size_bucket = {}
    if resolved:
        buckets: dict[str, dict] = {
            f"small_under_{SIZE_BUCKET_SMALL}": {"wins": 0, "total": 0},
            f"medium_{SIZE_BUCKET_SMALL}_to_{SIZE_BUCKET_MEDIUM}": {"wins": 0, "total": 0},
            f"large_over_{SIZE_BUCKET_MEDIUM}": {"wins": 0, "total": 0},
        }

        for trade in resolved:
            pnl = compute_trade_pnl(trade)
            if trade.cost_basis < SIZE_BUCKET_SMALL:
                bucket_key = f"small_under_{SIZE_BUCKET_SMALL}"
            elif trade.cost_basis <= SIZE_BUCKET_MEDIUM:
                bucket_key = f"medium_{SIZE_BUCKET_SMALL}_to_{SIZE_BUCKET_MEDIUM}"
            else:
                bucket_key = f"large_over_{SIZE_BUCKET_MEDIUM}"

            buckets[bucket_key]["total"] += 1
            if pnl > 0:
                buckets[bucket_key]["wins"] += 1

        for key, data in buckets.items():
            if data["total"] > 0:
                pct_bets_won_by_size_bucket[key] = {
                    "win_rate": round(data["wins"] / data["total"], 4),
                    "n_bets": data["total"],
                    "n_wins": data["wins"],
                }

    # ─── Size Distribution ──────────────────────────────────────────────

    percentiles = {
        "p10": round(float(np.percentile(arr, 10)), 2),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "p50": round(float(np.percentile(arr, 50)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
        "p99": round(float(np.percentile(arr, 99)), 2),
    }

    return {
        "avg_position_usd": round(avg_position_usd, 2),
        "median_bet_size_usd": round(median_bet_size_usd, 2),
        "position_size_variance": round(position_size_variance, 4),
        "largest_single_bet_usd": round(largest_single_bet_usd, 2),
        "smallest_single_bet_usd": round(smallest_single_bet_usd, 2),
        "total_volume_usd": round(total_volume_usd, 2),
        "n_trades": len(trades),
        "bet_size_trend": bet_size_trend_details,
        "pct_bets_won_by_size_bucket": pct_bets_won_by_size_bucket,
        "size_distribution_percentiles": percentiles,
    }
