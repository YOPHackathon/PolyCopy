"""
Polymarket Wallet Copyability Evaluator.

Consumes wallet addresses from an Upstash Redis queue, fetches full wallet data
from MongoDB, runs a 5-stage LLM evaluation pipeline via OpenRouter to determine
if a wallet is profitably copyable, and stores structured reports back to MongoDB.
"""

__version__ = "1.0.0"
