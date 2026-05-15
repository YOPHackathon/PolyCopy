import time
from pymongo import MongoClient

from config import POLL_INTERVAL, MONGO_URI, MONGO_DB
from poller import poll_polly
from redis_queue import enqueue
from filters import filter_wallet
from leaderboard_poller import start_leaderboard_thread

def main():
    # Initialize MongoDB connection
    mongo_client = MongoClient(MONGO_URI)
    db = mongo_client[MONGO_DB]

    # Start leaderboard poller in background (top 1000 every 3 min)
    start_leaderboard_thread(db)

    last_ts = None
    print(f"Crawler started — polling every {POLL_INTERVAL}s")
    while True:
        try:
            # 1. Poll new wallets (returns a set of wallet addresses)
            new_wallets, last_ts = poll_polly(last_ts)
            
            # 2. Process each wallet individually
            for addr in new_wallets:
                # Pass the db to the filter
                if filter_wallet(addr, db):
                    enqueue(addr)
                    print(f"Pushed: {addr}")
                    
        except Exception as e:
            print(f"Error in poll cycle: {e}")

        time.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    main()
