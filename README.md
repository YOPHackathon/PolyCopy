# PolyCopy
**Master repository of PolyCopy** - Agentic due-diligence reviewer for Polymarket accounts copy-trading.  
🏆 *2nd place @ Bar Ilan University Hackathon 2026*

PolyCopy is an automated intelligence pipeline that crawls Polymarket trades, evaluates the profitability and strategy of traders using LLMs, and presents a curated list of accounts that are profitable to copy-trade. 

## 🏗 Architecture & Flow

The system is fully containerized using Docker Compose and consists of 5 main components:

1. **Crawler**: 
   - **Fetching**: Continuously polls the Polymarket Data API (trades) using cursor pagination.
   - **Validation & Filtering**: It deduplicates the fetched wallets using an in-memory set and checks MongoDB to ensure they aren't already processed. Finally, it queries the Polymarket Leaderboard API to confirm the wallet has a *positive lifetime PnL* before queuing.
   - **Ingestion**: Pushes these verified, profitable wallets into the Upstash Redis queue (`new-users`).

2. **Metrics-Agent**:
   - **Data Gathering**: Pops wallets from the queue and enriches them by fetching their full trade history, market metadata, and current open positions.
   - **Intelligent Short-Circuiting**: Performs a preliminary PnL check and halts processing for non-profitable accounts to save resources.
   - **Calculations & Simulation**: Computes advanced performance metrics including ROI, Win Rate, Brier Score, and Alpha detection. It also categorizes sizing buckets, consistency scores, and runs a **copy-trading simulation** (accounting for latency, slippage, and spread estimation).
   - **Handoff**: Pushes the enriched, mathematically-profitable wallets into the secondary queue (`wallets-to-eval`).

3. **Evaluation-Agent (5-Stage LLM Pipeline)**:
   - Pops from the `wallets-to-eval` queue, compresses the wallet document, and runs it through a 5-stage LLM due-diligence pipeline:
     - **Stage 1**: *Behavior Fingerprinting* (Gemini 2.5 Pro) - Analyzes the trader's behavioral patterns and style.
     - **Stage 2**: *Financial Reality Check* (Gemini 2.5 Pro) - Validates if the on-chain gains are statistically reproducible or pure luck.
     - **Stage 3**: *Sector Analysis* (Gemini 2.5 Flash) - Identifies domains where the trader has a demonstrable edge.
     - **Stage 4**: *Final Verdict* (Claude 3.5 Sonnet) - Synthesizes all data to determine if the wallet is practically and profitably copyable.
     - **Stage 5**: *Contradiction Check* (Gemini 2.5 Flash) - Ensures the generated report is logically sound without internal contradictions.
   - Saves the final evaluation report back to MongoDB.

4. **Simulator (Backend + Frontend)**:
   - **Backend** (`simulator-backend` on port `8000`): Connects to MongoDB and serves the enriched wallet data, simulated metrics, and the 5-stage LLM evaluation reports via a RESTful API.
   - **Frontend** (`simulator-frontend` on port `5000`): Consumes the backend API to act as your actual platform and dashboard. This is where end-users browse evaluated wallets, read the due diligence reports, and decide whether to initiate copy-trading based on the system's recommendations.

5. **MongoDB**:
   - Stores raw trades, wallet data, and final evaluation reports.
   - Can be run locally via the Docker Compose stack or connected to a remote cloud instance.

```mermaid
graph LR
    A[Polymarket API] -->|Trades/Leaderboard| B(Crawler)
    B -->|Raw Data| DB[(MongoDB)]
    B -->|Wallet ID| Q1[Redis: new-users]
    Q1 --> C(Metrics-Agent)
    C -->|Intelligence| Q2[Redis: wallets-to-eval]
    Q2 --> D(Evaluation-Agent)
    D -->|Final Report| DB
    DB --> E(Simulator Backend)
    E --> F[Simulator Frontend]
```

## ⚙️ Environment Variables

Before running the application, you must define the environment variables. 

1. Copy the example file:
   ```bash
   cp .env.example .env
   ```
2. Fill in the required keys:
   - `OPENROUTER_API_KEY`: Your OpenRouter API key for LLM calls.
   - `UPSTASH_REST_URL` & `UPSTASH_REST_TOKEN`: The Upstash Redis REST API credentials (used by the Crawler).
   - `UPSTASH_TCP_URL`: The Redis TCP connection string (used by the Agents). Example: `redis://default:<token>@<url>:6379`.

**Optional Overrides:**
- `MONGODB_URI`: Defaults to `mongodb://mongodb:27017` (the local Docker container). Change this if using a remote MongoDB instance like MongoDB Atlas.
- `LLM_MODEL`: Defaults to `openai/gpt-4o-mini`.
- *Refer to `.env.example` for additional tuning parameters like polling intervals and queue keys.*

## 🚀 How to Run

### Option A: Using Local MongoDB (Default)
If you want to run the database locally inside Docker:
1. Open `docker-compose.yml`.
2. Uncomment the `mongodb` service block and its `volumes`.
3. Uncomment the `depends_on: - mongodb` blocks in all the other services (`crawler`, `metrics-agent`, `evaluation-agent`, `simulator-backend`).

### Option B: Using Remote MongoDB
If you are using an external MongoDB (e.g., MongoDB Atlas):
1. Keep the `mongodb` service and `depends_on` blocks commented out in `docker-compose.yml`.
2. Update the `MONGODB_URI` in `.env` to point to your remote instance.

### Booting the Stack

Once your `.env` is configured, simply run:
```bash
docker-compose up --build
```
*(Add `-d` to run in detached mode).*

**Access the application:**
- **Frontend Dashboard:** [http://localhost:5000](http://localhost:5000)
- **Backend API:** [http://localhost:8000](http://localhost:8000)

## 🛑 Stopping the Application
To stop the application and clean up containers:
```bash
docker-compose down
```
*(Add `-v` if you also want to wipe the local MongoDB data volume).*