import requests
from config import MONGO_COLLECTION

# In-memory cache to prevent duplicate processing within this session
_seen_addresses = set()

def is_valid_address(addr):
    """Basic Ethereum address validation (starts with 0x and is 42 chars)."""
    return isinstance(addr, str) and addr.startswith("0x") and len(addr) == 42

def is_new_locally(addr):
    """Check local cache for duplicates. Returns True if first time seeing this address."""
    if addr in _seen_addresses:
        return False
    return True

def check_mongo(addr, db):
    """Check MongoDB. If it exists, add to local cache and reject."""
    if db is None:
        return True
    doc = db[MONGO_COLLECTION].find_one({"wallet_id": addr})
    if doc:
        # It's in the DB, so we add it to the local cache so we don't query the DB again
        _seen_addresses.add(addr)
        print("filtered out" + addr)
        return False
    
    # It's completely new. Add to local cache so we don't process it again this session.
    _seen_addresses.add(addr)
    return True

def is_profitable(addr):
    """
    Check if a wallet is profitable using the Polymarket leaderboard API.
    Returns True if pnl > 0, False otherwise.
    """
    try:
        url = f"https://data-api.polymarket.com/v1/leaderboard?user={addr}&timePeriod=ALL"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            if data and isinstance(data, list) and len(data) > 0:
                pnl = float(data[0].get('pnl', 0))
                print(f"user {addr} has PnL {pnl}")
                return pnl > 0
            return False
        else:
            print(f"Failed to fetch leaderboard for {addr}: Status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"Error checking PnL for {addr}: {e}")
        return False

def filter_wallet(addr, db):
    """Run a single address through the filter pipeline. Returns True if valid, unique, and has positive PnL."""
    # Fast local checks
    if not is_valid_address(addr):
        return False
    if not is_new_locally(addr):
        return False
        
    # Database check
    if not check_mongo(addr, db):
        return False
        
    # Expensive external API call
    if not is_profitable(addr):
        return False
        
    return True
