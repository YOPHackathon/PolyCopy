# Polymarket Wallet Crawler

A containerized, high-frequency Python crawler that polls the Polymarket Trades API to collect unique, profitable wallet addresses. Discovered wallets are deduplicated, verified against a MongoDB database to prevent re-processing, and pushed to an Upstash Redis queue for downstream ingestion.

## Architecture

The crawler operates on a simple, fast loop:
1. **Poll**: Fetches the latest trades from the Polymarket Data API every `0.5s` using cursor pagination.
2. **Filter & Deduplicate**:
   - **Validation**: Checks that the address is a standard 42-character Ethereum address starting with `0x`.
   - **Local Cache**: Checks an in-memory set to ensure the wallet hasn't been processed in the current session.
   - **MongoDB Check**: Verifies the wallet does not already exist in the `wallets` collection.
   - **PnL Check**: Queries the Polymarket Leaderboard API (`/v1/leaderboard`) to ensure the wallet has a positive lifetime PnL.
3. **Queue**: Valid, profitable, completely new wallets are immediately pushed to an Upstash Redis list (`new-users`) using `LPUSH`.

## Prerequisites

- Docker & Docker Compose
- Upstash Redis Account
- MongoDB Cluster

## Configuration

Environment variables are managed in `.env` (which should not be committed to source control). Create a `.env` file in the root directory:

```env
POLL_INTERVAL=0.5

# MongoDB Configuration
MONGO_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?appName=<app>
MONGO_DB=
MONGO_COLLECTION=

# Upstash Redis Configuration
UPSTASH_REDIS_URL=https://<your-redis-url>.upstash.io
UPSTASH_REDIS_TOKEN=<your-redis-token>
UPSTASH_QUEUE_NAME=
```

## Running the Crawler

The easiest way to run the crawler is via Docker Compose:

```bash
docker compose up --build -d
```

To view the live logs:
```bash
docker compose logs -f
```

## Development

To run locally without Docker:
1. `pip install -r requirements.txt`
2. Configure `.env`
3. `python main.py`