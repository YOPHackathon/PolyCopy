from fastapi import APIRouter, HTTPException, Query
import httpx
import asyncio
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime, timedelta

router = APIRouter()

class TradeResponse(BaseModel):
    title: str
    side: str
    amount: float
    price: float

async def fetch_market_title(market_id: str) -> str:
    """
    Fetch market title from Gamma API.
    """
    url = f"https://gamma-api.polymarket.com/markets/{market_id}"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url)
            if response.status_code == 200:
                data = response.json()
                return data.get("question", "Unknown Market")
        except Exception:
            pass
    return "Unknown Market"

@router.get("/search/user")
async def search_user(q: str, limit: Optional[int] = Query(10, alias="limit_per_type")):
    """
    Search for a Polymarket user by username or pseudonym.
    """
    url = "https://gamma-api.polymarket.com/public-search"
    params = {
        "q": q,
        "search_profiles": "true",
        "limit_per_type": limit
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            profiles = data.get("profiles", [])
            return [
                {
                    "username": profile.get("name") or profile.get("pseudonym"),
                    "wallet_id": profile.get("proxyWallet")
                }
                for profile in profiles
            ]
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=f"Polymarket API error: {e}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.get("/trades/{wallet_id}", response_model=List[TradeResponse])
async def get_user_trades(wallet_id: str, limit: int = 3):
    """
    Fetch the last trades for a specific Polymarket user.
    """
    url = "https://data-api.polymarket.com/trades"
    params = {
        "user": wallet_id,
        "limit": limit
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
            trades_data = response.json()
            
            results = []
            for trade in trades_data:
                # Extract market ID - might be asset_id or condition_id
                # Based on Polymarket Data API docs, trades usually have 'market_id' or 'condition_id'
                market_id = trade.get("market_id") or trade.get("condition_id")
                
                # Fetch title if not present in trade data
                title = trade.get("title") or trade.get("market_title")
                if not title and market_id:
                    title = await fetch_market_title(market_id)
                
                results.append(TradeResponse(
                    title=title or "Unknown Market",
                    side=trade.get("side", "UNKNOWN"),
                    amount=float(trade.get("size", 0)),
                    price=float(trade.get("price", 0))
                ))
            return results
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=f"Polymarket Data API error: {e}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@router.get("/bettor/{wallet_id}")
async def get_bettor(wallet_id: str):
    """
    Fetch comprehensive bettor data from Polymarket APIs.
    """
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            client.get("https://data-api.polymarket.com/v1/leaderboard", params={"user": wallet_id, "timePeriod": "ALL"}),
            client.get("https://data-api.polymarket.com/positions", params={"user": wallet_id}),
            client.get("https://data-api.polymarket.com/activity", params={"user": wallet_id, "limit": 100}),
            return_exceptions=True
        )

        leaderboard_res, positions_res, activity_res = results

        bettor_data = {
            "id": wallet_id,
            "walletAddress": wallet_id,
            "username": None,
            "profileImage": None,
            "rank": None,
            "metrics": {
                "realizedPnl": 0.0,
                "unrealizedPnl": 0.0,
                "roi": 0.0,
                "winRate": 0.0,
                "volume": 0.0,
                "amountOfBets": 0,
            }
        }

        # 1. Leaderboard
        if isinstance(leaderboard_res, httpx.Response) and leaderboard_res.status_code == 200:
            lb_data = leaderboard_res.json()
            user_info = None
            if isinstance(lb_data, list) and len(lb_data) > 0:
                user_info = lb_data[0]
            elif isinstance(lb_data, dict):
                user_info = lb_data
            
            if user_info:
                bettor_data["username"] = user_info.get("userName") or user_info.get("pseudonym")
                bettor_data["profileImage"] = user_info.get("profileImage")
                
                rank_str = user_info.get("rank")
                if rank_str and str(rank_str).isdigit():
                    bettor_data["rank"] = int(rank_str)

                bettor_data["metrics"]["realizedPnl"] = float(user_info.get("pnl", 0.0))
                bettor_data["metrics"]["volume"] = float(user_info.get("vol", 0.0))

        # 2. Positions
        if isinstance(positions_res, httpx.Response) and positions_res.status_code == 200:
            pos_data = positions_res.json()
            if isinstance(pos_data, list):
                unrealized_pnl = 0.0
                for pos in pos_data:
                    current_val = float(pos.get("currentValue", 0.0))
                    initial_val = float(pos.get("initialValue", 0.0))
                    unrealized_pnl += (current_val - initial_val)
                bettor_data["metrics"]["unrealizedPnl"] = unrealized_pnl

        # 3. Activity (Approximate Win Rate using REDEEM events)
        if isinstance(activity_res, httpx.Response) and activity_res.status_code == 200:
            act_data = activity_res.json()
            if isinstance(act_data, list):
                bettor_data["metrics"]["amountOfBets"] = len(act_data)
                wins = sum(1 for act in act_data if act.get("type") == "REDEEM")
                if len(act_data) > 0:
                    bettor_data["metrics"]["winRate"] = (wins / len(act_data)) * 100

        # Calculate ROI
        realized = bettor_data["metrics"]["realizedPnl"]
        unrealized = bettor_data["metrics"]["unrealizedPnl"]
        volume = bettor_data["metrics"]["volume"]

        if volume > 0:
            bettor_data["metrics"]["roi"] = ((realized + unrealized) / volume) * 100
        elif realized + unrealized > 0:
            bettor_data["metrics"]["roi"] = float('inf')

        return bettor_data

@router.get("/debug/simulate/{wallet_id}")
async def debug_simulate(wallet_id: str):
    """Debug: show raw trade + market resolution data for the first few trades."""
    import json as _json
    url = "https://data-api.polymarket.com/trades"
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(url, params={"user": wallet_id, "limit": 5})
        trades = res.json() if res.status_code == 200 else []

    debug_out = []
    for t in trades:
        cid = t.get("conditionId")
        outcome = t.get("outcome")
        entry = {
            "trade_keys": list(t.keys()),
            "conditionId": cid,
            "asset": t.get("asset"),
            "outcome": outcome,
            "side": t.get("side"),
            "price": t.get("price"),
        }
        if cid:
            async with httpx.AsyncClient(timeout=10.0) as client:
                gr = await client.get("https://gamma-api.polymarket.com/markets", params={"condition_id": cid})
                if gr.status_code == 200:
                    gdata = gr.json()
                    m = gdata[0] if gdata else {}
                    try:
                        outcomes_raw = m.get("outcomes", "[]")
                        prices_raw = m.get("outcomePrices", "[]")
                        outcomes = _json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else outcomes_raw
                        prices = _json.loads(prices_raw) if isinstance(prices_raw, str) else prices_raw
                    except Exception as e:
                        outcomes, prices = [], [str(e)]
                    entry["gamma_closed"] = m.get("closed")
                    entry["gamma_outcomes"] = outcomes
                    entry["gamma_outcomePrices"] = prices
                    entry["gamma_outcomes_raw_type"] = type(m.get("outcomes")).__name__
                    entry["gamma_prices_raw_type"] = type(m.get("outcomePrices")).__name__
                    entry["outcome_in_outcomes"] = outcome in outcomes if outcomes else False
                else:
                    entry["gamma_error"] = gr.status_code
        debug_out.append(entry)
    return debug_out

# --- Simulation Endpoint Models ---

class SimulationRequest(BaseModel):
    time_period: str  # "1w" or "1m"
    delay_seconds: int
    starting_balance: float
    amount_per_bet: float
    fee_percentage: float

class SimulatedTrade(BaseModel):
    title: str
    side: str
    original_size: float
    copier_size: float
    original_price: float
    simulated_price: float
    slippage_percent: float
    status: str  # "won", "lost", "open", "skipped"
    pnl: float
    date: str

class GraphDataPoint(BaseModel):
    date: str
    copy_pnl: float
    bettor_pnl: float

class SimulationResponse(BaseModel):
    total_pnl: float
    win_rate: float
    copy_gap: float
    total_trades: int
    resolved_trades: int
    open_trades: int
    skipped_trades: int
    graph_data: List[GraphDataPoint]
    slippage_table: List[SimulatedTrade]
    trades: List[SimulatedTrade]


async def fetch_market_resolutions(condition_ids: list) -> dict:
    """
    Fetch resolution status from CLOB API (the only API that correctly filters by condition_id).
    Returns: {condition_id: {"resolved": bool, "outcome_winners": {"Yes": bool, "No": bool}}}
    """
    results = {}
    semaphore = asyncio.Semaphore(10)

    async def fetch_one(cid: str):
        async with semaphore:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    # CLOB API correctly looks up market by condition_id
                    res = await client.get(f"https://clob.polymarket.com/markets/{cid}")
                    if res.status_code == 200:
                        market = res.json()
                        is_closed = market.get("closed", False)

                        # CLOB tokens array has winner field directly
                        outcome_winners = {}
                        for token in market.get("tokens", []):
                            name = token.get("outcome")  # "Yes" or "No"
                            winner = token.get("winner", False)
                            if name:
                                outcome_winners[name] = winner

                        results[cid] = {
                            "resolved": is_closed,
                            "outcome_winners": outcome_winners
                        }
            except Exception:
                pass

    await asyncio.gather(*[fetch_one(cid) for cid in condition_ids if cid])
    return results


@router.post("/simulate/{wallet_id}", response_model=SimulationResponse)
async def run_simulation(wallet_id: str, req: SimulationRequest):
    """
    Run a fixed-size copy-trading simulation using actual market outcomes.
    """
    # 1. Fetch Trades
    url = "https://data-api.polymarket.com/trades"
    params = {"user": wallet_id, "limit": 500}

    async with httpx.AsyncClient() as client:
        try:
            res = await client.get(url, params=params)
            res.raise_for_status()
            trades_data = res.json()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to fetch trades: {e}")

    # 2. Filter by Time Period
    now = datetime.utcnow()
    days_back = 7 if req.time_period == "1w" else 30
    cutoff_date = now - timedelta(days=days_back)

    filtered_trades = []
    for t in trades_data:
        ts = t.get("timestamp")
        try:
            if isinstance(ts, (int, float)):
                trade_date = datetime.utcfromtimestamp(ts)
            else:
                trade_date = datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=None)
        except:
            trade_date = now
        if trade_date >= cutoff_date:
            filtered_trades.append((trade_date, t))

    filtered_trades.sort(key=lambda x: x[0])

    if not filtered_trades and trades_data:
        # Hackathon Fallback: use most recent trades if none in the time window
        for t in trades_data[:50]:
            ts = t.get("timestamp")
            try:
                if isinstance(ts, (int, float)):
                    trade_date = datetime.utcfromtimestamp(ts)
                else:
                    trade_date = datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=None)
            except:
                trade_date = now
            filtered_trades.append((trade_date, t))
        filtered_trades.sort(key=lambda x: x[0])
        if filtered_trades:
            cutoff_date = filtered_trades[0][0] - timedelta(days=1)

    if not filtered_trades:
        return SimulationResponse(
            total_pnl=0.0, win_rate=0.0, copy_gap=0.0,
            total_trades=0, resolved_trades=0, open_trades=0, skipped_trades=0,
            graph_data=[], slippage_table=[], trades=[]
        )

    # 3. Fetch actual market resolution data for all unique condition IDs
    unique_conditions = set()
    for _, t in filtered_trades:
        cid = t.get("conditionId")
        if cid:
            unique_conditions.add(cid)

    market_resolutions = await fetch_market_resolutions(list(unique_conditions))

    # 4. Simulation Loop — Fixed Bet Sizing + Actual Outcomes
    copier_balance = req.starting_balance
    bettor_pnl_accum = 0.0  # Bettor PnL (normalized to same fixed bet size for fair comparison)

    simulated_trades = []
    daily_pnl = {}

    start_str = cutoff_date.strftime("%Y-%m-%d")
    daily_pnl[start_str] = {"copy_pnl": 0.0, "bettor_pnl": 0.0}

    total_slippage = 0.0
    wins = 0
    losses = 0
    open_count = 0
    skipped_count = 0

    for trade_date, trade in filtered_trades:
        date_str = trade_date.strftime("%Y-%m-%d")

        side = trade.get("side", "BUY")

        # Skip SELL trades — copy trading only copies entries
        if side == "SELL":
            skipped_count += 1
            continue

        original_size = float(trade.get("size", 0))
        original_price = float(trade.get("price", 0))
        if original_price <= 0 or original_size <= 0:
            skipped_count += 1
            continue

        # Bankruptcy check — stop if out of funds
        if copier_balance <= 0:
            break

        # Fixed bet sizing — capped at remaining balance
        copier_size = min(req.amount_per_bet, copier_balance)

        # Slippage: fee + delay penalty (0.1% per 10s delay)
        delay_penalty = (req.delay_seconds / 10) * 0.001
        total_fee_rate = (req.fee_percentage / 100) + delay_penalty

        simulated_price = original_price * (1 + total_fee_rate)
        if simulated_price > 0.99:
            simulated_price = 0.99

        slippage_percent = ((simulated_price - original_price) / original_price) * 100
        total_slippage += slippage_percent

        # Determine outcome from actual market resolution
        condition_id = trade.get("conditionId")
        trade_outcome = trade.get("outcome")  # "Yes" or "No"
        resolution = market_resolutions.get(condition_id)

        status = "open"
        won = False

        if resolution and resolution["resolved"] and trade_outcome:
            outcome_winners = resolution.get("outcome_winners", {})
            if trade_outcome in outcome_winners:
                won = outcome_winners[trade_outcome]
                status = "won" if won else "lost"

        # Calculate PnL
        if status == "won":
            wins += 1
            # Shares bought at entry price, each pays out $1 on win
            copier_profit = (copier_size / simulated_price) - copier_size
            bettor_profit = (copier_size / original_price) - copier_size
        elif status == "lost":
            losses += 1
            copier_profit = -copier_size
            bettor_profit = -copier_size
        else:
            # Open / unresolvable — mark with zero PnL (position still live)
            open_count += 1
            copier_profit = 0.0
            bettor_profit = 0.0

        copier_balance += copier_profit
        bettor_pnl_accum += bettor_profit

        # Update daily PnL
        daily_pnl[date_str] = {
            "copy_pnl": copier_balance - req.starting_balance,
            "bettor_pnl": bettor_pnl_accum
        }

        title = trade.get("title") or trade.get("market_title") or f"Market {(condition_id or 'unknown')[:12]}"

        simulated_trades.append(SimulatedTrade(
            title=title,
            side=side,
            original_size=original_size,
            copier_size=copier_size,
            original_price=original_price,
            simulated_price=simulated_price,
            slippage_percent=slippage_percent,
            status=status,
            pnl=copier_profit,
            date=trade_date.strftime("%Y-%m-%d %H:%M")
        ))

    # 5. Format continuous graph data (fill missing days)
    graph_data = []
    current_date = cutoff_date
    last_copy = 0.0
    last_bettor = 0.0

    while current_date <= now:
        d_str = current_date.strftime("%Y-%m-%d")
        if d_str in daily_pnl:
            last_copy = daily_pnl[d_str]["copy_pnl"]
            last_bettor = daily_pnl[d_str]["bettor_pnl"]

        graph_data.append(GraphDataPoint(
            date=d_str,
            copy_pnl=last_copy,
            bettor_pnl=last_bettor
        ))
        current_date += timedelta(days=1)

    resolved_count = wins + losses

    return SimulationResponse(
        total_pnl=copier_balance - req.starting_balance,
        win_rate=(wins / resolved_count) * 100 if resolved_count > 0 else 0.0,
        copy_gap=(total_slippage / len(simulated_trades)) if simulated_trades else 0.0,
        total_trades=len(simulated_trades),
        resolved_trades=resolved_count,
        open_trades=open_count,
        skipped_trades=skipped_count,
        graph_data=graph_data,
        slippage_table=simulated_trades[-10:],
        trades=simulated_trades
    )
