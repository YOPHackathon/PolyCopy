import os
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URL = os.environ.get("MONGO_URL", "")
DB_NAME = "Hackathon"

client = None

def get_db():
    global client
    if client is None:
        if not MONGO_URL:
            raise RuntimeError("MONGO_URL environment variable is not set")
        client = AsyncIOMotorClient(MONGO_URL)
    return client[DB_NAME]
