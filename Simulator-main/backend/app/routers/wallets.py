from fastapi import APIRouter
from typing import List, Optional
import httpx
import asyncio
from app.db import get_db
from pydantic import BaseModel

router = APIRouter()


class BettorMetrics(BaseModel):
    realizedPnl: Optional[float] = 0
    roi: Optional[float] = 0
    winRate: Optional[float] = 0
    volume: Optional[float] = 0


class BettorScores(BaseModel):
    consistency: Optional[int] = None
    edgeQuality: Optional[int] = None
    copyViability: Optional[int] = None
    skillVsFluke: Optional[int] = None


class VerifiedBettorResponse(BaseModel):
    id: str
    walletAddress: str
    username: Optional[str] = None
    profileImage: Optional[str] = None
    rank: Optional[int] = None
    metrics: BettorMetrics
    copyable: str
    sectorsToFollow: List[str] = []
    sectorsToIgnore: List[str] = []
    traderProfile: Optional[str] = None
    recommendation: Optional[str] = None
    conditions: List[str] = []
    scores: Optional[BettorScores] = None


async def fetch_user_details(wallet_id: str):
    """Fetch basic profile info from Polymarket leaderboard API."""
    url = "https://data-api.polymarket.com/v1/leaderboard"
    params = {"user": wallet_id, "timePeriod": "ALL"}
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
                elif isinstance(data, dict):
                    return data
        except Exception:
            pass
    return None


@router.get("/verified-bettors", response_model=List[VerifiedBettorResponse])
async def get_verified_bettors():
    """Return wallets that are copyable (CONDITIONAL, YES, or DEPENDS), enriched with identity and copyability data."""
    db = get_db()
    collection = db["wallets"]

    # Filter: only copyable wallets
    query = {
        "copyability_eval.stages.verdict.copyable": {
            "$in": ["CONDITIONAL", "YES", "DEPENDS"]
        }
    }

    cursor = collection.find(query).sort("report.performance.total_pnl_usd", -1)

    wallet_docs = []
    async for doc in cursor:
        wallet_docs.append(doc)

    if not wallet_docs:
        return []

    # Fetch Polymarket identities in parallel
    tasks = [fetch_user_details(doc.get("wallet_address")) for doc in wallet_docs]
    user_details_list = await asyncio.gather(*tasks)

    results = []
    local_rank = 1

    for doc, details in zip(wallet_docs, user_details_list):
        perf = doc.get("report", {}).get("performance", {})
        verdict = doc.get("copyability_eval", {}).get("stages", {}).get("verdict", {})

        # Identity enrichment from Polymarket API
        username = None
        profile_image = None
        global_rank = None

        if details:
            username = details.get("userName") or details.get("pseudonym")
            profile_image = details.get("profileImage")
            global_rank_val = details.get("rank")
            if global_rank_val and str(global_rank_val).isdigit():
                global_rank = int(global_rank_val)

        # Performance metrics from MongoDB
        metrics = BettorMetrics(
            realizedPnl=perf.get("total_pnl_usd", 0),
            roi=perf.get("roi_total", 0) * 100 if perf.get("roi_total") is not None else 0,
            winRate=perf.get("win_rate_mean", 0) * 100 if perf.get("win_rate_mean") is not None else 0,
            volume=perf.get("total_volume_usd", 0),
        )

        # Copyability scores (extract just numeric values)
        raw_scores = verdict.get("scores", {})
        scores = BettorScores(
            consistency=raw_scores.get("consistency", {}).get("value"),
            edgeQuality=raw_scores.get("edge_quality", {}).get("value"),
            copyViability=raw_scores.get("copy_viability", {}).get("value"),
            skillVsFluke=raw_scores.get("skill_vs_fluke", {}).get("value"),
        )

        # Copyability verdict data
        sectors_follow = verdict.get("sectors_to_follow", [])
        sectors_ignore = verdict.get("sectors_to_ignore", [])
        conditions = verdict.get("conditions", [])
        recommendation = verdict.get("recommendation", "")
        trader_profile = verdict.get("trader_profile", "")

        # Ensure lists
        if not isinstance(sectors_follow, list):
            sectors_follow = []
        if not isinstance(sectors_ignore, list):
            sectors_ignore = []
        if not isinstance(conditions, list):
            conditions = []

        results.append(VerifiedBettorResponse(
            id=doc.get("wallet_address"),
            walletAddress=doc.get("wallet_address"),
            username=username,
            profileImage=profile_image,
            rank=global_rank or local_rank,
            metrics=metrics,
            copyable=verdict.get("copyable", "UNKNOWN"),
            sectorsToFollow=sectors_follow,
            sectorsToIgnore=sectors_ignore,
            traderProfile=trader_profile,
            recommendation=recommendation,
            conditions=conditions,
            scores=scores,
        ))
        local_rank += 1

    return results
