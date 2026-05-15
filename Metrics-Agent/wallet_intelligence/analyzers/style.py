"""
Style analyzer — trading style profiling with expanded metrics.
Covers: entry probability, time horizon, longshot bias, contrarian score,
position reversals, new market preference, trade frequency, profit realization
duration, and additional behavioral indicators.

Pure function: data in, dict out. No I/O.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import timedelta

import numpy as np

from wallet_intelligence.models.report import TradeRecord, MarketRecord
from wallet_intelligence.analyzers.performance import compute_trade_pnl

logger = logging.getLogger(__name__)


def analyze_style(
    resolved: list[TradeRecord],
    all_trades: list[TradeRecord],
    markets: dict[str, MarketRecord],
) -> dict:
    """
    Comprehensive trading style analysis.
    Uses both resolved and all trades for different metrics.
    """
    if not resolved:
        return {"error": "No resolved trades to analyze"}

    sorted_resolved = sorted(resolved, key=lambda t: t.timestamp)
    sorted_all = sorted(all_trades, key=lambda t: t.timestamp)

    result = {}

    # ─── Entry Probability Profile ──────────────────────────────────────

    entry_prices = [t.entry_price for t in resolved]
    result["avg_entry_probability"] = round(float(np.mean(entry_prices)), 4)
    result["median_entry_probability"] = round(float(np.median(entry_prices)), 4)
    result["entry_probability_std"] = round(float(np.std(entry_prices)), 4)

    # ─── Time Horizon ───────────────────────────────────────────────────

    days_to_expiry = []
    for trade in resolved:
        market = markets.get(trade.condition_id)
        if market and market.end_date:
            delta = (market.end_date - trade.timestamp).total_seconds() / 86400
            if delta >= 0:
                days_to_expiry.append(delta)

    if days_to_expiry:
        avg_days = float(np.mean(days_to_expiry))
        median_days = float(np.median(days_to_expiry))

        if avg_days < 7:
            time_horizon_profile = "scalper"
        elif avg_days <= 30:
            time_horizon_profile = "swing"
        else:
            time_horizon_profile = "long-horizon"

        result["avg_days_to_expiry_at_entry"] = round(avg_days, 2)
        result["median_days_to_expiry_at_entry"] = round(median_days, 2)
        result["time_horizon_profile"] = time_horizon_profile
    else:
        result["avg_days_to_expiry_at_entry"] = None
        result["time_horizon_profile"] = "unknown"

    # ─── Longshot Bias Score ────────────────────────────────────────────

    longshot_trades = [
        (t, compute_trade_pnl(t))
        for t in resolved
        if t.entry_price < 0.20
    ]

    if len(longshot_trades) >= 3:
        longshot_roi = (
            sum(p for _, p in longshot_trades)
            / sum(t.cost_basis for t, _ in longshot_trades)
        )
        result["longshot_bias_score"] = round(longshot_roi, 6)
        result["longshot_n_trades"] = len(longshot_trades)
    else:
        result["longshot_bias_score"] = None
        result["longshot_n_trades"] = len(longshot_trades)

    # ─── Contrarian Score ───────────────────────────────────────────────
    # Fraction of trades where wallet backed underdog and won,
    # or backed favorite and lost

    contrarian_count = 0
    for trade in resolved:
        pnl = compute_trade_pnl(trade)
        is_underdog = trade.entry_price < 0.50
        won = pnl > 0

        if (is_underdog and won) or (not is_underdog and not won):
            contrarian_count += 1

    result["contrarian_score"] = round(
        contrarian_count / len(resolved) if resolved else 0, 4
    )

    # ─── Position Reversal Rate ─────────────────────────────────────────
    # Same market, opposite side, within 48 hours

    reversal_count = 0
    for i, trade in enumerate(sorted_all):
        for j in range(i + 1, len(sorted_all)):
            other = sorted_all[j]
            # Stop searching if we're past 48h
            delta = (other.timestamp - trade.timestamp).total_seconds()
            if delta > 48 * 3600:
                break

            if (
                other.condition_id == trade.condition_id
                and other.side != trade.side
            ):
                reversal_count += 1
                break  # Only count one reversal per trade

    result["position_reversal_rate"] = round(
        reversal_count / len(sorted_all) if sorted_all else 0, 4
    )
    result["position_reversals_count"] = reversal_count

    # ─── New Market Preference ──────────────────────────────────────────
    # Trades placed within 48h of market creation

    new_market_trades = 0
    for trade in all_trades:
        market = markets.get(trade.condition_id)
        if market and market.created_at:
            hours_since_creation = (
                trade.timestamp - market.created_at
            ).total_seconds() / 3600
            if 0 <= hours_since_creation < 48:
                new_market_trades += 1

    result["pct_bets_new_markets"] = round(
        new_market_trades / len(all_trades) if all_trades else 0, 4
    )
    result["new_market_trades_count"] = new_market_trades

    # ─── Trade Frequency Analysis ───────────────────────────────────────

    if len(sorted_all) >= 2:
        time_deltas = []
        for i in range(1, len(sorted_all)):
            delta = (sorted_all[i].timestamp - sorted_all[i - 1].timestamp).total_seconds()
            time_deltas.append(delta)

        time_deltas_arr = np.array(time_deltas)
        result["trade_frequency"] = {
            "avg_seconds_between_trades": round(float(np.mean(time_deltas_arr)), 2),
            "median_seconds_between_trades": round(float(np.median(time_deltas_arr)), 2),
            "std_seconds_between_trades": round(float(np.std(time_deltas_arr)), 2),
            "min_seconds_between_trades": round(float(np.min(time_deltas_arr)), 2),
            "max_seconds_between_trades": round(float(np.max(time_deltas_arr)), 2),
            "avg_trades_per_day": round(86400 / float(np.mean(time_deltas_arr)), 2) if np.mean(time_deltas_arr) > 0 else 0,
        }

        # Classify trading frequency
        avg_per_day = result["trade_frequency"]["avg_trades_per_day"]
        if avg_per_day > 10:
            result["trade_frequency"]["classification"] = "high_frequency"
        elif avg_per_day > 2:
            result["trade_frequency"]["classification"] = "active"
        elif avg_per_day > 0.5:
            result["trade_frequency"]["classification"] = "moderate"
        else:
            result["trade_frequency"]["classification"] = "infrequent"
    else:
        result["trade_frequency"] = {"classification": "insufficient_data"}

    # ─── Profit Realization Duration ────────────────────────────────────
    # Time from bet placement to market resolution/close

    realization_durations = []
    for trade in resolved:
        market = markets.get(trade.condition_id)
        if market and market.end_date:
            duration = (market.end_date - trade.timestamp).total_seconds()
            if duration >= 0:
                realization_durations.append(duration)

    if realization_durations:
        dur_arr = np.array(realization_durations)
        result["profit_realization"] = {
            "avg_duration_hours": round(float(np.mean(dur_arr)) / 3600, 2),
            "median_duration_hours": round(float(np.median(dur_arr)) / 3600, 2),
            "std_duration_hours": round(float(np.std(dur_arr)) / 3600, 2),
            "min_duration_hours": round(float(np.min(dur_arr)) / 3600, 2),
            "max_duration_hours": round(float(np.max(dur_arr)) / 3600, 2),
            "avg_duration_days": round(float(np.mean(dur_arr)) / 86400, 2),
            "variance_days": round(float(np.var(dur_arr)) / (86400 ** 2), 4),
        }

        # Separate winning vs losing durations
        winning_durations = []
        losing_durations = []
        for trade in resolved:
            market = markets.get(trade.condition_id)
            if market and market.end_date:
                duration = (market.end_date - trade.timestamp).total_seconds()
                pnl = compute_trade_pnl(trade)
                if duration >= 0:
                    if pnl > 0:
                        winning_durations.append(duration)
                    else:
                        losing_durations.append(duration)

        if winning_durations:
            result["profit_realization"]["avg_winning_trade_duration_days"] = round(
                float(np.mean(winning_durations)) / 86400, 2
            )
        if losing_durations:
            result["profit_realization"]["avg_losing_trade_duration_days"] = round(
                float(np.mean(losing_durations)) / 86400, 2
            )
    else:
        result["profit_realization"] = {"error": "no_duration_data"}

    # ─── Timing Patterns ───────────────────────────────────────────────

    if sorted_all:
        hours = [t.timestamp.hour for t in sorted_all]
        weekdays = [t.timestamp.weekday() for t in sorted_all]  # 0=Monday

        # Most active hours
        hour_counts = defaultdict(int)
        for h in hours:
            hour_counts[h] += 1
        peak_hour = max(hour_counts, key=hour_counts.get) if hour_counts else None

        # Weekend vs weekday trading
        weekend_trades = sum(1 for d in weekdays if d >= 5)
        weekend_pct = weekend_trades / len(weekdays) if weekdays else 0

        result["timing_patterns"] = {
            "peak_trading_hour_utc": peak_hour,
            "weekend_trading_pct": round(weekend_pct, 4),
            "hour_distribution": {str(h): count for h, count in sorted(hour_counts.items())},
        }

    # ─── Conviction Level ──────────────────────────────────────────────
    # How far from 50% are their entries on average (confidence proxy)

    conviction_scores = [abs(t.entry_price - 0.5) for t in resolved]
    result["avg_conviction"] = round(float(np.mean(conviction_scores)), 4)
    result["high_conviction_pct"] = round(
        sum(1 for c in conviction_scores if c > 0.3) / len(conviction_scores), 4
    )

    # ─── Diversification ───────────────────────────────────────────────

    unique_markets = set(t.condition_id for t in all_trades)
    result["unique_markets_traded"] = len(unique_markets)
    result["avg_trades_per_market"] = round(
        len(all_trades) / len(unique_markets) if unique_markets else 0, 2
    )

    # Concentration: what % of volume is in top 3 markets
    market_volumes = defaultdict(float)
    for t in all_trades:
        market_volumes[t.condition_id] += t.cost_basis
    sorted_volumes = sorted(market_volumes.values(), reverse=True)
    total_vol = sum(sorted_volumes)
    top3_vol = sum(sorted_volumes[:3])
    result["top3_market_concentration"] = round(
        top3_vol / total_vol if total_vol > 0 else 0, 4
    )

    return result
