import time
import threading
import requests

from config import LEADERBOARD_URL, LEADERBOARD_POLL_INTERVAL, LEADERBOARD_LIMIT
from filters import filter_wallet
from redis_queue import enqueue


def fetch_leaderboard():
    """Fetch the top N wallets from the Polymarket leaderboard API.

    Returns:
        list: List of proxyWallet addresses from the leaderboard.
    """
    params = {
        "limit": LEADERBOARD_LIMIT,
        "timePeriod": "ALL",
    }

    response = requests.get(LEADERBOARD_URL, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    if not data or not isinstance(data, list):
        return []

    return [entry["proxyWallet"] for entry in data if "proxyWallet" in entry]


def leaderboard_loop(db):
    """Continuously poll the leaderboard every LEADERBOARD_POLL_INTERVAL seconds.

    Each cycle fetches the top wallets and runs them through the filter pipeline.
    Wallets that pass all filters are enqueued to Redis.

    Args:
        db: PyMongo database instance for the filter pipeline.
    """
    print(f"Leaderboard poller started — fetching top {LEADERBOARD_LIMIT} every {LEADERBOARD_POLL_INTERVAL}s")

    while True:
        try:
            wallets = fetch_leaderboard()
            print(f"Leaderboard: fetched {len(wallets)} wallets")

            pushed = 0
            for addr in wallets:
                if filter_wallet(addr, db):
                    enqueue(addr)
                    pushed += 1
                    print(f"Leaderboard pushed: {addr}")

            print(f"Leaderboard cycle done — pushed {pushed}/{len(wallets)}")

        except Exception as e:
            print(f"Error in leaderboard poll cycle: {e}")

        time.sleep(LEADERBOARD_POLL_INTERVAL)


def start_leaderboard_thread(db):
    """Start the leaderboard poller in a daemon thread.

    Args:
        db: PyMongo database instance for the filter pipeline.
    """
    thread = threading.Thread(target=leaderboard_loop, args=(db,), daemon=True)
    thread.start()
    return thread
