import os

# Polling
POLL_INTERVAL = float(os.getenv("POLL_INTERVAL", "0.5"))  # seconds

# Polymarket
POLYMARKET_TRADES_URL = os.getenv("POLYMARKET_TRADES_URL", "https://data-api.polymarket.com/trades")

# Leaderboard
LEADERBOARD_URL = os.getenv("LEADERBOARD_URL", "https://data-api.polymarket.com/v1/leaderboard")
LEADERBOARD_POLL_INTERVAL = float(os.getenv("LEADERBOARD_POLL_INTERVAL", "180"))  # 3 minutes
LEADERBOARD_LIMIT = int(os.getenv("LEADERBOARD_LIMIT", "1000"))

# MongoDB
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "crawler_db")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "wallets")

# Upstash Redis
UPSTASH_REDIS_URL = os.getenv("UPSTASH_REDIS_URL", "")
UPSTASH_REDIS_TOKEN = os.getenv("UPSTASH_REDIS_TOKEN", "")
UPSTASH_QUEUE_NAME = os.getenv("UPSTASH_QUEUE_NAME", "new-users")
