# 🧠 Wallet Intelligence Agent

A high-performance intelligence agent designed to analyze Polymarket wallet behavior, calculate advanced performance metrics, and simulate copy-trading profitability.

## 🚀 Key Features

- **Advanced Performance Analytics**: ROI, Win Rate, Brier Score, and Alpha detection.
- **Copy-Trading Simulation**: Realistic simulation of trade copying with latency, slippage, and spread estimation.
- **Intelligent Short-Circuiting**: Automatically skips expensive analysis for non-profitable wallets to save API limits.
- **Robust Data Pipeline**: Fallback mechanisms for non-CLOB market prices and resilient retry logic for Cloudflare-protected endpoints.
- **Asynchronous Architecture**: Powered by `aiohttp` and `Redis` for high-concurrency wallet processing.

## 🛠️ Tech Stack

- **Language**: Python 3.10+
- **Database**: MongoDB (Persistence), Redis (Job Queue)
- **APIs**: Polymarket Gamma, CLOB, and Data APIs
- **Containerization**: Docker

## 📋 Prerequisites

- Python 3.10+
- MongoDB instance
- Redis instance
- Upstash Redis (if using remote queue)

## ⚙️ Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```bash
MONGODB_URI=mongodb://...
UPSTASH_REDIS_URL=redis://...
REDIS_QUEUE_KEY=wallet_jobs
REDIS_EVAL_QUEUE_KEY=wallets-to-eval
```

## 🏃 Getting Started

### Local Setup
1. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/macOS
   ```
2. Install dependencies:
   ```bash
   pip install -r wallet_intelligence/requirements.txt
   ```
3. Run the worker:
   ```bash
   python -m wallet_intelligence.worker
   ```

### Docker Setup
1. Build the image:
   ```bash
   docker build -t wallet-agent .
   ```
2. Run the container:
   ```bash
   docker run --env-file wallet_intelligence/.env wallet-agent
   ```

## 🔄 Workflow

1. **Job Ingestion**: Pulls wallet addresses from the `wallet_jobs` Redis queue.
2. **Data Enrichment**: Fetches trade history, market metadata, and current positions.
3. **Early Exit**: If PnL is non-positive, it stops early to save resources.
4. **Deep Analysis**: Calculates sizing buckets, consistency scores, and runs copy-trading simulations for profitable accounts.
5. **Downstream Handoff**: Profitable wallets are automatically pushed to the `wallets-to-eval` queue for the next service.

## 📊 Logging

The agent uses a color-coded logging system for easy monitoring:
- 🔵 **Blue**: General status and skip events.
- 🟢 **Green**: Success and completion.
- 🟡 **Yellow**: Warnings and early exits.
- 🟣 **Magenta**: Successful hand-off to the evaluation queue.

---
Built for the Agents Hackathon.
