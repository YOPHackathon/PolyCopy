"""
Data models for the Wallet Intelligence Gatherer.
All structures are dataclasses with .to_dict() serialization.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


def _ts_to_dt(ts: int | float) -> datetime:
    """Convert Unix timestamp (seconds) to timezone-aware datetime."""
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def _dt_to_iso(dt: datetime | None) -> str | None:
    """Convert datetime to ISO 8601 string."""
    return dt.isoformat() if dt else None


# ─── Trade Record ────────────────────────────────────────────────────────────


@dataclass
class TradeRecord:
    """
    A single trade from the Polymarket Data API.
    Maps from: GET data-api.polymarket.com/trades?user={wallet}
    """

    condition_id: str          # Market condition ID (0x...)
    side: str                  # "BUY" or "SELL"
    entry_price: float         # 0-1 range, also the implied probability
    size: float                # Number of shares
    cost_basis: float          # entry_price * size (USD value)
    timestamp: datetime        # When the trade occurred
    asset_id: str              # Token ID — needed for price history / orderbook
    title: str                 # Market title
    outcome: str               # "Yes", "No", "Up", "Down", etc.
    outcome_index: int         # 0 or 1
    transaction_hash: str = "" # On-chain tx hash

    # Filled in after enrichment with market data
    resolution_price: float | None = None   # 0 or 1 for resolved markets
    resolved: bool = False
    event_title: str = ""      # Parent event title (for sector clustering)
    event_slug: str = ""       # Parent event slug

    @classmethod
    def from_api(cls, data: dict) -> TradeRecord:
        """Parse from Data API /trades response."""
        price = float(data.get("price", 0))
        size = float(data.get("size", 0))
        return cls(
            condition_id=data.get("conditionId", ""),
            side=data.get("side", "BUY").upper(),
            entry_price=price,
            size=size,
            cost_basis=price * size,
            timestamp=_ts_to_dt(int(data.get("timestamp", 0))),
            asset_id=data.get("asset", ""),
            title=data.get("title", ""),
            outcome=data.get("outcome", ""),
            outcome_index=int(data.get("outcomeIndex", 0)),
            transaction_hash=data.get("transactionHash", ""),
        )

    def to_dict(self) -> dict:
        return {
            "condition_id": self.condition_id,
            "side": self.side,
            "entry_price": self.entry_price,
            "size": self.size,
            "cost_basis": self.cost_basis,
            "timestamp": _dt_to_iso(self.timestamp),
            "asset_id": self.asset_id,
            "title": self.title,
            "outcome": self.outcome,
            "outcome_index": self.outcome_index,
            "transaction_hash": self.transaction_hash,
            "resolution_price": self.resolution_price,
            "resolved": self.resolved,
            "event_title": self.event_title,
            "event_slug": self.event_slug,
        }


# ─── Position Record ────────────────────────────────────────────────────────


@dataclass
class PositionRecord:
    """
    A position from the Polymarket Data API.
    Maps from: GET data-api.polymarket.com/positions?user={wallet}
    """

    condition_id: str
    asset_id: str
    size: float
    avg_price: float
    initial_value: float
    current_value: float
    cash_pnl: float
    percent_pnl: float
    cur_price: float
    title: str
    outcome: str
    outcome_index: int
    end_date: str
    redeemable: bool

    @classmethod
    def from_api(cls, data: dict) -> PositionRecord:
        return cls(
            condition_id=data.get("conditionId", ""),
            asset_id=data.get("asset", ""),
            size=float(data.get("size", 0)),
            avg_price=float(data.get("avgPrice", 0)),
            initial_value=float(data.get("initialValue", 0)),
            current_value=float(data.get("currentValue", 0)),
            cash_pnl=float(data.get("cashPnl", 0)),
            percent_pnl=float(data.get("percentPnl", 0)),
            cur_price=float(data.get("curPrice", 0)),
            title=data.get("title", ""),
            outcome=data.get("outcome", ""),
            outcome_index=int(data.get("outcomeIndex", 0)),
            end_date=data.get("endDate", ""),
            redeemable=bool(data.get("redeemable", False)),
        )

    def to_dict(self) -> dict:
        return asdict(self)


# ─── Market Record ───────────────────────────────────────────────────────────


@dataclass
class MarketRecord:
    """
    Market metadata from the Polymarket Gamma API.
    Maps from: GET gamma-api.polymarket.com/markets?condition_id={id}
    """

    condition_id: str
    question: str
    event_title: str           # Parent event title — for sector clustering
    event_slug: str
    tags: list[str] = field(default_factory=list)
    end_date: datetime | None = None
    created_at: datetime | None = None
    closed: bool = False
    resolved: bool = False
    resolution_price: float | None = None
    clob_token_ids: list[str] = field(default_factory=list)
    outcome_prices: list[float] = field(default_factory=list)
    outcomes: list[str] = field(default_factory=list)

    @classmethod
    def from_api(cls, data: dict) -> MarketRecord:
        """Parse from Gamma API /markets response."""
        import json

        # Extract event info
        events = data.get("events", [])
        event_title = events[0].get("title", "") if events else ""
        event_slug = events[0].get("slug", "") if events else ""

        # Parse clob token IDs from JSON string
        clob_ids_raw = data.get("clobTokenIds", "[]")
        try:
            clob_ids = json.loads(clob_ids_raw) if isinstance(clob_ids_raw, str) else clob_ids_raw
        except (json.JSONDecodeError, TypeError):
            clob_ids = []

        # Parse outcome prices
        prices_raw = data.get("outcomePrices", "[]")
        try:
            prices = json.loads(prices_raw) if isinstance(prices_raw, str) else prices_raw
            prices = [float(p) for p in prices]
        except (json.JSONDecodeError, TypeError, ValueError):
            prices = []

        # Parse outcomes
        outcomes_raw = data.get("outcomes", "[]")
        try:
            outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else outcomes_raw
        except (json.JSONDecodeError, TypeError):
            outcomes = []

        # Parse dates
        end_date = None
        if data.get("endDate"):
            try:
                end_date = datetime.fromisoformat(data["endDate"].replace("Z", "+00:00"))
            except (ValueError, TypeError):
                pass

        created_at = None
        if data.get("createdAt"):
            try:
                created_at = datetime.fromisoformat(data["createdAt"].replace("Z", "+00:00"))
            except (ValueError, TypeError):
                pass

        # Determine resolution
        is_closed = bool(data.get("closed", False))
        resolution_price = None

        # Only mark as resolved if outcomePrices are actually 0 or 1
        # (not intermediate trading prices like 0.535)
        resolved = False
        if is_closed and prices:
            # Check if all outcome prices are clean 0 or 1 (with tolerance)
            is_cleanly_resolved = all(
                abs(p) < 0.02 or abs(p - 1.0) < 0.02 for p in prices
            )
            if is_cleanly_resolved:
                resolved = True
                resolution_price = round(prices[0])  # Snap to 0 or 1

        return cls(
            condition_id=data.get("conditionId", ""),
            question=data.get("question", ""),
            event_title=event_title,
            event_slug=event_slug,
            end_date=end_date,
            created_at=created_at,
            closed=is_closed,
            resolved=resolved,
            resolution_price=resolution_price,
            clob_token_ids=clob_ids,
            outcome_prices=prices,
            outcomes=outcomes,
        )

    def to_dict(self) -> dict:
        return {
            "condition_id": self.condition_id,
            "question": self.question,
            "event_title": self.event_title,
            "event_slug": self.event_slug,
            "tags": self.tags,
            "end_date": _dt_to_iso(self.end_date),
            "created_at": _dt_to_iso(self.created_at),
            "closed": self.closed,
            "resolved": self.resolved,
            "resolution_price": self.resolution_price,
            "clob_token_ids": self.clob_token_ids,
            "outcome_prices": self.outcome_prices,
            "outcomes": self.outcomes,
        }


# ─── Bet Copy Sample ────────────────────────────────────────────────────────


@dataclass
class BetCopySample:
    """
    A single copy simulation sample — what would happen if you
    copied a wallet's trade N seconds after they made it.
    """

    condition_id: str
    market_title: str
    sector: str
    wallet_entry_price: float
    copy_entry_price: float      # Actual price at trade.timestamp + COPY_DELAY_SECONDS
    spread_at_copy: float        # Orderbook spread (best_ask - best_bid)
    slippage_est: float          # COPY_SIMULATION_SIZE_USD / depth_usd * 0.5
    outcome: float               # Resolution price (0 or 1)
    copy_pnl: float              # PnL from copy trade after spread and slippage
    wallet_pnl: float            # Wallet's actual PnL
    edge_erosion: float          # wallet_pnl - copy_pnl

    def to_dict(self) -> dict:
        return asdict(self)


# ─── Wallet Intelligence Report ────────────────────────────────────────────


@dataclass
class WalletIntelligenceReport:
    """
    The complete intelligence report for a wallet.
    Includes all analysis results and raw data references.
    """

    wallet_address: str
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    config: dict = field(default_factory=dict)

    # Raw data counts
    total_trades: int = 0
    resolved_trades: int = 0
    unresolved_trades: int = 0
    total_markets: int = 0
    total_positions: int = 0

    # Analysis results
    activity: dict = field(default_factory=dict)
    performance: dict = field(default_factory=dict)
    consistency: dict = field(default_factory=dict)
    sizing: dict = field(default_factory=dict)
    sectors: dict = field(default_factory=dict)
    style: dict = field(default_factory=dict)
    copy_simulation: dict = field(default_factory=dict)

    # Data quality notes
    data_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "wallet_address": self.wallet_address,
            "generated_at": _dt_to_iso(self.generated_at),
            "config": self.config,
            "total_trades": self.total_trades,
            "resolved_trades": self.resolved_trades,
            "unresolved_trades": self.unresolved_trades,
            "total_markets": self.total_markets,
            "total_positions": self.total_positions,
            "activity": self.activity,
            "performance": self.performance,
            "consistency": self.consistency,
            "sizing": self.sizing,
            "sectors": self.sectors,
            "style": self.style,
            "copy_simulation": self.copy_simulation,
            "data_notes": self.data_notes,
        }
