"""
Wallet Intelligence Gatherer — Main Entrypoint

Orchestrates the full pipeline:
1. Fetch trades and positions from Polymarket
2. Fetch market metadata for all traded markets
3. Enrich trades with resolution data
4. Run copy simulation with real price data
5. Run all analyzers (performance, consistency, sizing, sectors, style)
6. Build WalletIntelligenceReport
7. Save EVERYTHING to MongoDB (trades, markets, positions, metrics, report)
8. Return the report as a serializable dict

Usage:
  python -m wallet_intelligence.main <wallet_address> [--wallet-id <id>]
"""

from __future__ import annotations

import asyncio
import argparse
import json
import logging
import sys
import os
from datetime import datetime, timezone

import aiohttp
from motor.motor_asyncio import AsyncIOMotorClient

from wallet_intelligence.config import (
    MONGODB_URI,
    MONGODB_DB_NAME,
    COPY_DELAY_SECONDS,
    COPY_SAMPLE_SIZE,
    COPY_SIMULATION_SIZE_USD,
    LOOKBACK_DAYS,
    ROLLING_WINRATE_WINDOW,
    SIM_FIXED_SPREAD,
    SIM_FIXED_SLIPPAGE,
)
from wallet_intelligence.models.report import (
    TradeRecord,
    MarketRecord,
    BetCopySample,
    WalletIntelligenceReport,
)
from wallet_intelligence.utils.cache import MongoCache
from wallet_intelligence.utils.db import WalletDB
from wallet_intelligence.fetchers.trades import fetch_all_trades, fetch_all_positions
from wallet_intelligence.fetchers.markets import fetch_markets
from wallet_intelligence.fetchers.prices import fetch_price_at_time, fetch_price_series
from wallet_intelligence.fetchers.orderbook import fetch_orderbook
from wallet_intelligence.analyzers.performance import analyze_performance, compute_trade_pnl
from wallet_intelligence.analyzers.consistency import analyze_consistency
from wallet_intelligence.analyzers.sizing import analyze_sizing
from wallet_intelligence.analyzers.sectors import analyze_sectors
from wallet_intelligence.analyzers.style import analyze_style

# ─── Logging Setup ──────────────────────────────────────────────────────────

# Create logs directory if it doesn't exist
os.makedirs("logs", exist_ok=True)
log_file = "logs/agent.log"

# Define formats
FILE_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
CONSOLE_FORMAT = "%(message)s"  # Clean console format

# Base logger configuration
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# Remove existing handlers
for handler in root_logger.handlers[:]:
    root_logger.removeHandler(handler)

# File Handler (Detailed)
file_handler = logging.FileHandler(log_file)
file_handler.setFormatter(logging.Formatter(FILE_FORMAT))
root_logger.addHandler(file_handler)

# Console Handler (Lean)
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))
root_logger.addHandler(console_handler)

logger = logging.getLogger(__name__)

# Console Colors
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


# ─── Main Pipeline ──────────────────────────────────────────────────────────


async def analyze_wallet(
    wallet_address: str,
    wallet_id: str | None = None,
) -> dict:
    """
    Full wallet intelligence pipeline.

    Args:
        wallet_address: The Polymarket wallet/proxy wallet address
        wallet_id: Unique identifier from the queue (defaults to wallet_address)

    Returns:
        Complete WalletIntelligenceReport as a dict
    """
    wallet_id = wallet_id or wallet_address
    logger.info(f"═══ Starting analysis for wallet {wallet_address} (ID: {wallet_id}) ═══")

    # ─── Setup ──────────────────────────────────────────────────────────

    mongo_client = AsyncIOMotorClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
    db = mongo_client[MONGODB_DB_NAME]
    cache = MongoCache(db)
    wallet_db = WalletDB(db)

    # Test MongoDB connection & ensure indexes
    mongo_available = False
    try:
        await mongo_client.admin.command("ping")
        await wallet_db.ensure_indexes()
        mongo_available = True
        logger.info("MongoDB connected successfully")
    except Exception as e:
        logger.warning(
            f"MongoDB not available ({e}). "
            f"Continuing without cache/persistence — data will only be in the output JSON."
        )

    data_notes: list[str] = []
    if not mongo_available:
        data_notes.append("MongoDB was not available — data not persisted to database")

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        async with aiohttp.ClientSession(headers=headers) as session:

            # ─── Step 1: Fetch Trades & Positions ───────────────────────

            logger.info(f"{CYAN}Step 1: Fetching trades and positions...{RESET}")

            trades = await fetch_all_trades(wallet_address, session, cache)
            positions = await fetch_all_positions(wallet_address, session, cache)

            logger.info(f"  → {len(trades)} trades, {len(positions)} positions")

            if not trades:
                logger.warning("No trades found for this wallet")
                report = WalletIntelligenceReport(
                    wallet_address=wallet_address,
                    data_notes=["No trades found for this wallet in the lookback period"],
                )
                report_dict = report.to_dict()
                return report_dict

            # ─── Step 2: Fetch Market Metadata ──────────────────────────

            logger.info(f"{CYAN}Step 2: Fetching market metadata...{RESET}")

            unique_condition_ids = list(set(t.condition_id for t in trades))
            markets = await fetch_markets(unique_condition_ids, session, cache)

            logger.info(f"{GREEN}  → {len(markets)} markets loaded{RESET}")

            # ─── Step 3: Enrich Trades with Market Data ─────────────────

            logger.info(f"{CYAN}Step 3: Enriching trades with resolution data...{RESET}")

            resolved_trades = []
            unresolved_trades = []

            for trade in trades:
                market = markets.get(trade.condition_id)
                if market:
                    trade.event_title = market.event_title
                    trade.event_slug = market.event_slug

                    if market.resolved and market.resolution_price is not None:
                        trade.resolved = True
                        # Determine resolution for the specific outcome the trader bet on
                        if market.outcome_prices:
                            try:
                                raw_res = market.outcome_prices[trade.outcome_index]
                                # Snap to 0 or 1
                                trade.resolution_price = round(raw_res)
                            except IndexError:
                                trade.resolution_price = round(market.resolution_price)
                        else:
                            trade.resolution_price = round(market.resolution_price)

                        # Include both BUY and SELL trades for accurate PnL math
                        # (A SELL trade offsets a BUY trade's resolution PnL)
                        resolved_trades.append(trade)
                    else:
                        # Check positions data for additional resolution info
                        pos_match = _find_position_match(trade, positions)
                        if pos_match and pos_match.redeemable and pos_match.cur_price == 0:
                            # Position is redeemable with 0 current price → resolved as loss
                            trade.resolved = True
                            trade.resolution_price = 0.0
                            resolved_trades.append(trade)
                        elif pos_match and pos_match.redeemable and pos_match.cur_price == 1:
                            trade.resolved = True
                            trade.resolution_price = 1.0
                            resolved_trades.append(trade)
                        else:
                            unresolved_trades.append(trade)
                else:
                    unresolved_trades.append(trade)

            logger.info(
                f"  → {len(resolved_trades)} resolved, {len(unresolved_trades)} unresolved"
            )

            if not resolved_trades:
                data_notes.append(
                    "No resolved trades found — performance metrics are unavailable. "
                    "All trades may be in markets that haven't closed yet."
                )

            # ─── Step 4: Early Performance Check ────────────────────────

            perf = analyze_performance(resolved_trades) if resolved_trades else {}
            total_pnl = perf.get("total_pnl_usd", 0.0)

            # ─── Step 5: Diagnostic Metrics ──────────────────────────────
            
            # These are calculated even for losing wallets to provide diagnostic value
            # Consistency
            consistency = analyze_consistency(resolved_trades) if resolved_trades else {}
            # Sizing
            sizing = analyze_sizing(trades, resolved_trades)
            # Sectors
            overall_roi = perf.get("roi_total", 0.0)
            sectors = analyze_sectors(resolved_trades, markets, overall_roi) if resolved_trades else {}
            # Style
            style = analyze_style(resolved_trades, trades, markets) if resolved_trades else {}

            # ─── Step 6: Early Performance Check & Short-circuit ────────
            
            if total_pnl <= 0:
                logger.info(f"{YELLOW}{BOLD}Step 6: Skipping expensive simulation - PnL is non-positive (${total_pnl}){RESET}")
                activity = _compute_activity_summary(trades, positions)
                
                config_snapshot = {
                    "copy_simulation_size_usd": COPY_SIMULATION_SIZE_USD,
                    "copy_sim_fixed_spread": SIM_FIXED_SPREAD,
                    "copy_sim_fixed_slippage": SIM_FIXED_SLIPPAGE,
                    "lookback_days": LOOKBACK_DAYS,
                    "rolling_winrate_window": ROLLING_WINRATE_WINDOW,
                }

                report = WalletIntelligenceReport(
                    wallet_address=wallet_address,
                    config=config_snapshot,
                    total_trades=len(trades),
                    resolved_trades=len(resolved_trades),
                    unresolved_trades=len(unresolved_trades),
                    total_markets=len(markets),
                    total_positions=len(positions),
                    activity=activity,
                    performance=perf,
                    consistency=consistency,
                    sizing=sizing,
                    sectors=sectors,
                    style=style,
                )
                report.data_notes.append(f"Analysis short-circuited: non-positive PnL (${total_pnl})")
                report_dict = report.to_dict()
                report_dict["saved_to_db"] = False

                if mongo_available and resolved_trades:
                    try:
                        await wallet_db.save_wallet(
                            wallet_id=wallet_id,
                            wallet_address=wallet_address,
                            report=report_dict,
                            trades=[t.to_dict() for t in trades],
                            markets={k: v.to_dict() for k, v in markets.items()},
                            metrics={
                                "performance": perf, 
                                "activity": activity,
                                "sectors": sectors,
                                "sizing": sizing,
                                "consistency": consistency,
                                "style": style
                            }
                        )
                        report_dict["saved_to_db"] = True
                    except: pass
                return report_dict

            # ─── Step 7: Simulation ──────────────────────────────────────
            
            # Diagnostic metrics are already calculated, now we run the simulation
            logger.info(f"{CYAN}Step 7: Running copy simulation...{RESET}")

            copy_samples = await _run_copy_simulation(
                resolved_trades, markets, session, cache
            )
            copy_simulation = _aggregate_copy_results(copy_samples)

            if not copy_samples:
                data_notes.append(
                    "Copy simulation unavailable — no price history found for sampled trades"
                )

            logger.info(f"{GREEN}  → All analyzers complete{RESET}")

            # ─── Step 6: Activity Summary ───────────────────────────────

            activity = _compute_activity_summary(trades, positions)

            # ─── Step 7: Build Report ───────────────────────────────────

            logger.info("Step 6: Building report...")

            config_snapshot = {
                "copy_delay_seconds": COPY_DELAY_SECONDS,
                "copy_sample_size": COPY_SAMPLE_SIZE,
                "copy_simulation_size_usd": COPY_SIMULATION_SIZE_USD,
                "copy_sim_fixed_spread": SIM_FIXED_SPREAD,
                "copy_sim_fixed_slippage": SIM_FIXED_SLIPPAGE,
                "lookback_days": LOOKBACK_DAYS,
                "rolling_winrate_window": ROLLING_WINRATE_WINDOW,
            }

            report = WalletIntelligenceReport(
                wallet_address=wallet_address,
                config=config_snapshot,
                total_trades=len(trades),
                resolved_trades=len(resolved_trades),
                unresolved_trades=len(unresolved_trades),
                total_markets=len(markets),
                total_positions=len(positions),
                activity=activity,
                performance=perf,
                consistency=consistency,
                sizing=sizing,
                sectors=sectors,
                style=style,
                copy_simulation=copy_simulation,
                data_notes=data_notes,
            )

            # ─── Step 9: Finalize Report Dict ───────────────────────────

            report_dict = report.to_dict()
            report_dict["saved_to_db"] = False  # Default

            # ─── Step 10: Save Everything to MongoDB ─────────────────────

            if mongo_available:
                # Only save if we have resolved trades (meaning we have performance metrics)
                if not resolved_trades:
                    logger.warning(f"Skipping database save for {wallet_address}: No resolved trades available.")
                    return report_dict

                logger.info("Step 7: Saving all data to MongoDB (Hackathon.wallets)...")

                try:
                    await wallet_db.save_wallet(
                        wallet_id=wallet_id,
                        wallet_address=wallet_address,
                        report=report_dict,
                        trades=[t.to_dict() for t in trades],
                        markets={k: v.to_dict() for k, v in markets.items()},
                        positions=[p.to_dict() for p in positions],
                        metrics={
                            "performance": perf,
                            "consistency": consistency,
                            "sizing": sizing,
                            "sectors": sectors,
                            "style": style,
                            "copy_simulation": copy_simulation,
                            "activity": activity,
                        },
                    )

                    logger.info("All data saved to MongoDB successfully")
                    report_dict["saved_to_db"] = True
                except Exception as e:
                    logger.error(f"Failed to save to MongoDB: {e}")
            else:
                logger.info("Step 7: Skipping MongoDB save (not available)")

            logger.info(f"═══ Analysis complete for {wallet_address} ═══")
            return report_dict

    finally:
        mongo_client.close()


# ─── Helper Functions ───────────────────────────────────────────────────────


def _find_position_match(trade: TradeRecord, positions: list) -> object | None:
    """Find a matching position for a trade."""
    for pos in positions:
        if pos.condition_id == trade.condition_id and pos.asset_id == trade.asset_id:
            return pos
    return None


def _compute_activity_summary(trades: list[TradeRecord], positions: list) -> dict:
    """Compute overall activity metrics."""
    if not trades:
        return {}

    sorted_trades = sorted(trades, key=lambda t: t.timestamp)
    first_trade = sorted_trades[0].timestamp
    last_trade = sorted_trades[-1].timestamp
    span_days = max((last_trade - first_trade).total_seconds() / 86400, 1)

    return {
        "first_trade": first_trade.isoformat(),
        "last_trade": last_trade.isoformat(),
        "trading_span_days": round(span_days, 1),
        "total_trades": len(trades),
        "avg_trades_per_day": round(len(trades) / span_days, 2),
        "unique_markets": len(set(t.condition_id for t in trades)),
        "active_positions": len(positions),
        "buy_count": sum(1 for t in trades if t.side == "BUY"),
        "sell_count": sum(1 for t in trades if t.side == "SELL"),
    }


async def _run_copy_simulation(
    resolved_trades: list[TradeRecord],
    markets: dict[str, MarketRecord],
    session: aiohttp.ClientSession,
    cache: MongoCache,
) -> list[BetCopySample]:
    """
    Simulate copying trades with a delay.
    For each sampled trade, fetch the ACTUAL price at trade.timestamp + COPY_DELAY_SECONDS.
    """
    if not resolved_trades:
        return []

    # Sample trades (prefer recent ones with good data)
    sample = resolved_trades[-COPY_SAMPLE_SIZE:]

    samples: list[BetCopySample] = []

    for trade in sample:
        # ONLY simulate BUY trades (entries). 
        # Simulating exits (SELL) without position tracking is inaccurate.
        if trade.side != "BUY":
            continue

        try:
            market = markets.get(trade.condition_id)
            if not market:
                continue

            token_id = trade.asset_id
            if not token_id:
                continue

            # Fetch price at copy time (trade timestamp + delay)
            copy_ts = int(trade.timestamp.timestamp()) + COPY_DELAY_SECONDS
            copy_price = await fetch_price_at_time(
                token_id=token_id,
                target_ts=copy_ts,
                session=session,
                cache=cache,
                condition_id=trade.condition_id,
            )

            if copy_price is None:
                continue

            # Use realistic constants for historical simulation 
            # (Live orderbooks are stale for historical trades)
            spread = SIM_FIXED_SPREAD
            slippage_est = SIM_FIXED_SLIPPAGE

            if trade.resolution_price is None:
                continue

            resolution = trade.resolution_price

            # Wallet PnL (for comparison)
            wallet_pnl = (resolution - trade.entry_price) * trade.size

            # Copy PnL
            # We assume we pay the ask price (copy_price usually being mid or last trade)
            # Add half spread and slippage. 
            effective_copy_price = copy_price + (spread * 0.5) + slippage_est
            
            # CRITICAL: Cap price at 0.999 to avoid impossible math
            effective_copy_price = min(0.999, max(0.001, effective_copy_price))
            
            copy_shares = COPY_SIMULATION_SIZE_USD / effective_copy_price
            copy_pnl = (resolution - effective_copy_price) * copy_shares

            sector = market.event_title if market else "Unknown"

            sample_obj = BetCopySample(
                condition_id=trade.condition_id,
                market_title=trade.title,
                sector=sector,
                wallet_entry_price=trade.entry_price,
                copy_entry_price=copy_price,
                spread_at_copy=spread,
                slippage_est=round(slippage_est, 6),
                outcome=resolution,
                copy_pnl=round(copy_pnl, 4),
                wallet_pnl=round(wallet_pnl, 4),
                edge_erosion=round(wallet_pnl - copy_pnl, 4),
            )
            samples.append(sample_obj)

        except Exception as e:
            logger.warning(f"Copy simulation error for trade {trade.condition_id}: {e}")
            continue

    logger.info(f"  → {len(samples)} copy simulation samples generated")
    return samples


def _aggregate_copy_results(samples: list[BetCopySample]) -> dict:
    """Aggregate copy simulation results into summary statistics."""
    if not samples:
        return {"error": "No copy simulation samples available"}

    import numpy as np

    wallet_pnls = [s.wallet_pnl for s in samples]
    copy_pnls = [s.copy_pnl for s in samples]
    edge_erosions = [s.edge_erosion for s in samples]
    spreads = [s.spread_at_copy for s in samples]
    slippages = [s.slippage_est for s in samples]

    # Price deltas (how much price moved in the delay)
    price_deltas = [
        abs(s.copy_entry_price - s.wallet_entry_price) for s in samples
    ]

    return {
        "n_samples": len(samples),
        "sample_wallet_total_pnl": round(sum(wallet_pnls), 4),
        "sample_copy_total_pnl": round(sum(copy_pnls), 4),
        "avg_edge_erosion": round(float(np.mean(edge_erosions)), 4),
        "total_edge_erosion": round(sum(edge_erosions), 4),
        "avg_spread_at_copy": round(float(np.mean(spreads)), 6),
        "avg_slippage_est": round(float(np.mean(slippages)), 6),
        "avg_price_delta_at_copy": round(float(np.mean(price_deltas)), 6),
        "max_price_delta_at_copy": round(float(np.max(price_deltas)), 6),
        "sample_copy_win_rate": round(
            sum(1 for p in copy_pnls if p > 0) / len(copy_pnls), 4
        ),
        "sample_wallet_win_rate": round(
            sum(1 for p in wallet_pnls if p > 0) / len(wallet_pnls), 4
        ),
        "samples": [s.to_dict() for s in samples],
    }


# ─── CLI Entry Point ───────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="Wallet Intelligence Gatherer — Polymarket wallet analysis"
    )
    parser.add_argument(
        "wallet_address",
        help="Polymarket wallet or proxy wallet address (0x...)",
    )
    parser.add_argument(
        "--wallet-id",
        default=None,
        help="Unique identifier from the queue (defaults to wallet_address)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output file path for the report JSON (optional)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose/debug logging",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    report = asyncio.run(analyze_wallet(args.wallet_address, args.wallet_id))

    # Output
    report_json = json.dumps(report, indent=2, default=str)

    if args.output:
        with open(args.output, "w") as f:
            f.write(report_json)
        logger.info(f"Report saved to {args.output}")
    else:
        print(report_json)


if __name__ == "__main__":
    main()
