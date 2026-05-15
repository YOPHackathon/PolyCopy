"""
Data preparation layer for the Wallet Copyability Evaluator.

Compresses raw MongoDB wallet documents to fit within LLM context windows
(~8,000-12,000 tokens) and validates data quality before spending tokens.
"""

from __future__ import annotations

import logging
from copy import deepcopy

from eval_agent.config import TRADE_WINDOW_SIZE

logger = logging.getLogger(__name__)


class InsufficientDataError(Exception):
    """Raised when a wallet document fails the data quality gate."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def validate_data_quality(doc: dict) -> tuple[bool, str]:
    """
    Validate that a wallet document has enough data for evaluation.
    """
    metrics = doc.get("metrics", {})

    # Check resolved trades - require at least 1
    total_resolved = metrics.get("performance", {}).get("total_resolved", 0)
    if not total_resolved or total_resolved <= 0:
        return False, "INSUFFICIENT_DATA: metrics.performance.total_resolved is 0 or missing"

    # Check trades array
    trades = doc.get("trades")
    if not trades or not isinstance(trades, list) or len(trades) == 0:
        return False, "INSUFFICIENT_DATA: trades array is empty or missing"

    # Check copy simulation samples
    copy_sim = metrics.get("copy_simulation", {})
    samples = copy_sim.get("samples")
    if samples is None:
        return False, "INSUFFICIENT_DATA: metrics.copy_simulation.samples is missing"

    return True, ""


def _truncate_trades(trades: list[dict], window: int = TRADE_WINDOW_SIZE) -> list[dict]:
    """
    Keep first `window` and last `window` trades for temporal spread.
    Drops transaction_hash and asset_id from each trade.
    """
    cleaned = []
    for trade in trades:
        t = {k: v for k, v in trade.items() if k not in ("transaction_hash", "asset_id")}
        cleaned.append(t)

    if len(cleaned) <= window * 2:
        return cleaned

    return cleaned[:window] + cleaned[-window:]




def _extract_market_titles(doc: dict) -> list[str]:
    """
    Extract unique market titles from both 'markets' dict and 'trades' list.
    """
    titles = set()
    markets = doc.get("markets", {})
    if isinstance(markets, dict):
        for m in markets.values():
            if q := m.get("question"): titles.add(q)
            elif t := m.get("event_title"): titles.add(t)

    trades = doc.get("trades", [])
    for t in trades:
        if title := t.get("title"): titles.add(title)
        elif et := t.get("event_title"): titles.add(et)
    
    return list(titles)


def compress_wallet_doc(doc: dict) -> dict:
    """
    Compress a raw MongoDB wallet document for LLM consumption.
    """
    compressed = {}
    metrics = doc.get("metrics", {})
    total_resolved = metrics.get("performance", {}).get("total_resolved", 0)

    # Wallet identifiers
    compressed["wallet_id"] = doc.get("wallet_id", "")
    compressed["wallet_address"] = doc.get("wallet_address", "")

    # Data Quality Notes for the LLM
    notes = []
    if total_resolved < 20:
        notes.append(f"WARNING: Small sample size ({total_resolved} resolved trades). Financial metrics (ROI, Win Rate, EV) are statistically weak and should be distrusted.")
    
    copy_sim = metrics.get("copy_simulation", {})
    wallet_pnl = copy_sim.get("wallet_total_pnl", 0)
    copy_pnl = copy_sim.get("copy_total_pnl", 0)
    if copy_pnl < -10 and wallet_pnl > 0 and wallet_pnl < 1:
        notes.append("WARNING: Possible simulation error detected. Copy PnL loss is disproportionately large compared to wallet profit. Cross-check trade sizes.")

    compressed["data_quality_notes"] = notes

    # Full metrics
    compressed["metrics"] = deepcopy(metrics)

    # Truncated trades
    raw_trades = doc.get("trades", [])
    compressed["trades"] = _truncate_trades(raw_trades)
    compressed["trade_count_original"] = len(raw_trades)
    compressed["trade_count_compressed"] = len(compressed["trades"])

    # All positions
    compressed["positions"] = doc.get("positions", [])

    # Unique market titles (flat list)
    compressed["market_titles"] = _extract_market_titles(doc)

    # Metadata
    compressed["created_at"] = doc.get("created_at")
    compressed["updated_at"] = doc.get("updated_at")

    logger.info(
        f"Compressed wallet doc: {len(raw_trades)} trades → {compressed['trade_count_compressed']}, "
        f"{len(compressed['market_titles'])} unique markets"
    )

    return compressed
