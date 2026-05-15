"""
Consistency analyzer — rolling win rates, trend detection, monthly stability.
Pure function: data in, dict out. No I/O.
"""

from __future__ import annotations

import logging
from collections import defaultdict

import numpy as np
from scipy import stats

from wallet_intelligence.config import ROLLING_WINRATE_WINDOW
from wallet_intelligence.models.report import TradeRecord
from wallet_intelligence.analyzers.performance import compute_trade_pnl

logger = logging.getLogger(__name__)


def analyze_consistency(resolved: list[TradeRecord]) -> dict:
    """
    Analyze the consistency of a trader's performance over time.
    """
    if len(resolved) < ROLLING_WINRATE_WINDOW:
        return {
            "error": f"Need at least {ROLLING_WINRATE_WINDOW} resolved trades",
            "trade_count": len(resolved),
        }

    # Sort by timestamp
    sorted_trades = sorted(resolved, key=lambda t: t.timestamp)
    pnls = [compute_trade_pnl(t) for t in sorted_trades]
    wins = [1 if p > 0 else 0 for p in pnls]

    # ─── Rolling Win Rate ───────────────────────────────────────────────

    rolling_win_rates = []
    for i in range(len(wins) - ROLLING_WINRATE_WINDOW + 1):
        window = wins[i : i + ROLLING_WINRATE_WINDOW]
        rolling_win_rates.append(sum(window) / len(window))

    win_rate_std = float(np.std(rolling_win_rates))
    win_rate_min = float(min(rolling_win_rates))
    win_rate_max = float(max(rolling_win_rates))
    win_rate_mean = float(np.mean(rolling_win_rates))

    # ─── Win Rate Trend ─────────────────────────────────────────────────

    if len(rolling_win_rates) >= 3:
        x = np.arange(len(rolling_win_rates))
        slope, intercept, r_value, p_value, std_err = stats.linregress(
            x, rolling_win_rates
        )

        if slope > 0.001:
            win_rate_trend = "improving"
        elif slope < -0.001:
            win_rate_trend = "declining"
        else:
            win_rate_trend = "stable"

        trend_details = {
            "slope": round(float(slope), 6),
            "r_squared": round(float(r_value ** 2), 4),
            "p_value": round(float(p_value), 6),
            "classification": win_rate_trend,
        }
    else:
        win_rate_trend = "insufficient_data"
        trend_details = {"classification": "insufficient_data"}

    # ─── Monthly ROI Stability ──────────────────────────────────────────

    monthly_groups: dict[str, dict] = defaultdict(lambda: {"pnl": 0.0, "cost": 0.0})
    for trade, pnl in zip(sorted_trades, pnls):
        key = f"{trade.timestamp.year}-{trade.timestamp.month:02d}"
        monthly_groups[key]["pnl"] += pnl
        monthly_groups[key]["cost"] += trade.cost_basis

    monthly_rois = []
    for month_key, data in sorted(monthly_groups.items()):
        if data["cost"] > 0:
            monthly_rois.append(data["pnl"] / data["cost"])

    monthly_roi_std = float(np.std(monthly_rois)) if len(monthly_rois) >= 2 else None
    monthly_roi_mean = float(np.mean(monthly_rois)) if monthly_rois else None

    # ─── Consecutive Performance ────────────────────────────────────────

    # Check if recent performance diverges from overall
    if len(rolling_win_rates) >= 4:
        recent_quarter = rolling_win_rates[-(len(rolling_win_rates) // 4) :]
        early_quarter = rolling_win_rates[: len(rolling_win_rates) // 4]
        recent_vs_early = float(np.mean(recent_quarter) - np.mean(early_quarter))
    else:
        recent_vs_early = None

    return {
        "rolling_window_size": ROLLING_WINRATE_WINDOW,
        "rolling_win_rate_mean": round(win_rate_mean, 4),
        "win_rate_std": round(win_rate_std, 4),
        "win_rate_min": round(win_rate_min, 4),
        "win_rate_max": round(win_rate_max, 4),
        "win_rate_trend": trend_details,
        "monthly_roi_std": round(monthly_roi_std, 6) if monthly_roi_std is not None else None,
        "monthly_roi_mean": round(monthly_roi_mean, 6) if monthly_roi_mean is not None else None,
        "monthly_roi_values": {
            k: round(v, 6)
            for k, v in zip(
                sorted(monthly_groups.keys()),
                monthly_rois,
            )
        },
        "recent_vs_early_win_rate_delta": (
            round(recent_vs_early, 4) if recent_vs_early is not None else None
        ),
        "n_rolling_windows": len(rolling_win_rates),
        "n_months_analyzed": len(monthly_rois),
    }
