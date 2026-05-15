# Polymarket Wallet Copyability Evaluator

5-stage LLM evaluation pipeline that determines if a Polymarket wallet is profitably copyable.

## Architecture

```
Upstash Redis (wallets-to-eval queue)
    → Fetch wallet from MongoDB (wallets collection)
    → Compress document for LLM context
    → Stage 1: Behavior Fingerprinting (Gemini 2.5 Pro)
    → Stage 2: Financial Reality Check (Gemini 2.5 Pro)
    → Stage 3: Sector Analysis (Gemini 2.5 Flash)
    → Stage 4: Final Verdict (Claude Sonnet 4)
    → Stage 5: Contradiction Check (Gemini 2.5 Flash)
    → Store report on wallet document in MongoDB
```

## Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example eval_agent/.env
# Edit eval_agent/.env with your credentials
```

## Usage

```bash
# Start the worker (continuous polling)
python -m eval_agent.worker

# Process a single wallet and exit
python -m eval_agent.worker --once

# Push a wallet to the eval queue
python -m eval_agent.worker --push <WALLET_ID>

# Check queue depth
python -m eval_agent.worker --depth

# Enable debug logging
python -m eval_agent.worker -v
```

## Docker

```bash
docker build -t eval-agent .
docker run --env-file eval_agent/.env eval-agent
```

## Cost

~$0.05–0.10 per wallet evaluation across all 5 stages.
