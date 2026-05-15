"""
Performance analyzer — computes ROI, win rates, Brier score, drawdown, streaks.
Pure function: data in, dict out. No I/O.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from collections import defaultdict

import numpy as np

from wallet_intelligence.models.report import TradeRecord

logger = logging.getLogger(__name__)


def compute_trade_pnl(trade: TradeRecord) -> float:
    """
    Compute PnL for a single resolved trade.
    For BUY: (resolution_price - entry_price) * size
    For SELL: (entry_price - resolution_price) * size
    """
    if trade.resolution_price is None:
        return 0.0

    if trade.side == "BUY":
        return (trade.resolution_price - trade.entry_price) * trade.size
    else:  # SELL
        return (trade.entry_price - trade.resolution_price) * trade.size


def analyze_performance(resolved: list[TradeRecord]) -> dict:
    """
    Comprehensive performance analysis on resolved trades.
    """
    if not resolved:
        return {"error": "No resolved trades to analyze"}

    # Compute per-trade PnL
    pnls = [compute_trade_pnl(t) for t in resolved]
    cost_bases = [t.cost_basis for t in resolved]

    # Basic metrics
    total_pnl = sum(pnls)
    total_cost = sum(cost_bases)
    roi_total = total_pnl / total_cost if total_cost > 0 else 0.0

    # Time-windowed ROI
    now = datetime.now(timezone.utc)
    roi_30d = _roi_for_window(resolved, pnls, now, 30)
    roi_90d = _roi_for_window(resolved, pnls, now, 90)

    # Win rate
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    win_rate_mean = len(wins) / len(pnls) if pnls else 0.0

    # Average edge on winners
    winning_trades = [(t, p) for t, p in zip(resolved, pnls) if p > 0]
    avg_edge = (
        np.mean([p / t.cost_basis for t, p in winning_trades if t.cost_basis > 0])
        if winning_trades
        else 0.0
    )

    # Brier score — calibration measure
    # Lower is better. Measures how close entry_price (implied probability)
    # matches the actual outcome (resolution_price: 0 or 1)
    brier_scores = []
    for trade in resolved:
        if trade.resolution_price is not None:
            # For outcome_index 0 (Yes), the trade's entry_price represents prob of Yes
            # resolution_price for the outcome the trader bet on
            brier_scores.append(
                (trade.entry_price - trade.resolution_price) ** 2
            )
    brier_score = float(np.mean(brier_scores)) if brier_scores else None

    # Drawdown
    sorted_trades = sorted(resolved, key=lambda t: t.timestamp)
    sorted_pnls = [compute_trade_pnl(t) for t in sorted_trades]
    cumulative = np.cumsum(sorted_pnls)

    if len(cumulative) > 0:
        running_max = np.maximum.accumulate(cumulative)
        drawdowns = running_max - cumulative
        drawdown_max = float(np.max(drawdowns))
        drawdown_max_pct = float(drawdown_max / max(running_max.max(), 1e-10))
    else:
        drawdown_max = 0.0
        drawdown_max_pct = 0.0

    # Streaks
    win_streak_max, loss_streak_max = _compute_streaks(sorted_pnls)

    # Activity metrics
    months = set()
    for t in resolved:
        months.add((t.timestamp.year, t.timestamp.month))
    active_months = len(months)
    positions_per_month = len(resolved) / max(active_months, 1)

    # PnL distribution stats
    pnl_arr = np.array(pnls)
    avg_win = float(np.mean(wins)) if wins else 0.0
    avg_loss = float(np.mean(losses)) if losses else 0.0
    profit_factor = abs(sum(wins) / sum(losses)) if sum(losses) != 0 else float("inf")

    return {
        "roi_total": round(roi_total, 6),
        "roi_30d": round(roi_30d, 6) if roi_30d is not None else None,
        "roi_90d": round(roi_90d, 6) if roi_90d is not None else None,
        "total_pnl_usd": round(total_pnl, 2),
        "total_volume_usd": round(total_cost, 2),
        "win_rate_mean": round(win_rate_mean, 4),
        "avg_edge": round(float(avg_edge), 6),
        "avg_win_usd": round(avg_win, 2),
        "avg_loss_usd": round(avg_loss, 2),
        "profit_factor": round(profit_factor, 4) if profit_factor != float("inf") else None,
        "brier_score": round(brier_score, 6) if brier_score is not None else None,
        "drawdown_max_usd": round(drawdown_max, 2),
        "drawdown_max_pct": round(drawdown_max_pct, 4),
        "win_streak_max": win_streak_max,
        "loss_streak_max": loss_streak_max,
        "active_months": active_months,
        "positions_per_month": round(positions_per_month, 2),
        "total_resolved": len(resolved),
        "total_wins": len(wins),
        "total_losses": len(losses),
    }


def _roi_for_window(
    trades: list[TradeRecord],
    pnls: list[float],
    now: datetime,
    days: int,
) -> float | None:
    """Compute ROI for trades within the last N days."""
    cutoff = now - timedelta(days=days)
    window_pnl = 0.0
    window_cost = 0.0

    for trade, pnl in zip(trades, pnls):
        if trade.timestamp >= cutoff:
            window_pnl += pnl
            window_cost += trade.cost_basis

    if window_cost == 0:
        return None

    return window_pnl / window_cost


def _compute_streaks(pnls: list[float]) -> tuple[int, int]:
    """Compute max win and loss streaks from a time-sorted PnL list."""
    if not pnls:
        return 0, 0

    max_win = 0
    max_loss = 0
    current_win = 0
    current_loss = 0

    for pnl in pnls:
        if pnl > 0:
            current_win += 1
            current_loss = 0
            max_win = max(max_win, current_win)
        else:
            current_loss += 1
            current_win = 0
            max_loss = max(max_loss, current_loss)

    return max_win, max_loss
