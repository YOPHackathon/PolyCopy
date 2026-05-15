import json
from upstash_redis import Redis
from config import UPSTASH_REDIS_URL, UPSTASH_REDIS_TOKEN, UPSTASH_QUEUE_NAME

# Initialize Redis client
redis = Redis(url=UPSTASH_REDIS_URL, token=UPSTASH_REDIS_TOKEN)

def enqueue(wallet_address):
    """Push a single wallet address as JSON to the Redis list."""
    if not wallet_address:
        return
        
    payload = json.dumps({
        "address": wallet_address,
        "task": "assest"
    })
    
    redis.lpush(UPSTASH_QUEUE_NAME, payload)
