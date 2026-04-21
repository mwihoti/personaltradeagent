# AI Trade Bot — Phase 2

An autonomous cryptocurrency trading bot powered by large language models, real-time market analysis, funding rate signals, news sentiment, and macro indicators. Includes a web dashboard and full Telegram integration.

---

## Features

### Phase 1 — Foundation (Live)
- Multi-asset paper trading — BTC, ETH, SOL, BNB, ADA, AVAX
- AI decision engine via Groq (LLaMA 3.3 70B) with multi-timeframe confluence
- Technical indicators — RSI, MACD, Bollinger Bands, SMA 20/50/200
- Risk management — dynamic position sizing, stop-loss (2%), take-profit (4%)
- Telegram bot with live commands and trade notifications

### Phase 2 — Enhanced Analysis (Live)
- **Funding rate signals** — detects crowded longs/shorts on Bybit perpetuals
- **News & Reddit sentiment** — scored via Groq LLM, cached hourly per symbol
- **Fear & Greed Index** — Alternative.me, refreshed every 15 minutes
- **BTC on-chain metrics** — hash rate (EH/s), mempool size, 24h transactions via mempool.space
- **Gemma 4 chart analysis** — candlestick chart image sent to Google AI for pattern description
- **Web dashboard** — Bootstrap 5 + Chart.js, accessible via browser or Telegram Mini App
- **Backtesting engine** — historical replay with equity curve, win rate, max drawdown

---

## Project Structure

```
trade_agent/
├── main.py              # Main bot loop — orchestrates all modules
├── agent.py             # AI decision engine (Groq / LLaMA)
├── data.py              # Market data, indicators, funding rate (Bybit)
├── risk.py              # Position sizing and safety gate checks
├── executor.py          # Paper/live trade execution and portfolio state
├── telegram_bot.py      # Telegram commands and trade notifications
├── sentiment.py         # NewsAPI + Reddit sentiment pipeline
├── macro.py             # Fear & Greed index + BTC on-chain metrics
├── chart_analysis.py    # Gemma 4 candlestick chart image analysis
├── backtest.py          # Historical backtesting engine
├── dashboard.py         # Flask web dashboard server
├── config.py            # All configuration from environment variables
├── templates/
│   └── dashboard.html   # Web UI (Bootstrap 5 + Chart.js)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── COLAB_GUIDE.md       # Guide for running on Google Colab
```

---

## Quick Start

### 1. Clone and install

```bash
git clone <repo-url>
cd trade_agent
pip install -r requirements.txt
```

### 2. Configure environment

Copy and edit the environment file:

```bash
cp .env.example .env
nano .env
```

### 3. Run the bot

```bash
# Paper trading bot
python main.py

# Web dashboard (separate terminal)
python dashboard.py
```

Open the dashboard at `http://localhost:5000`

---

## Environment Variables

Create a `.env` file in the project root:

```env
# ── Trading ────────────────────────────────────────────────────────
SYMBOLS=BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT,ADA/USDT,AVAX/USDT
TIMEFRAMES=15m,30m,1h
CHECK_INTERVAL=900
PAPER_TRADING=true
STARTING_BALANCE=5.0

# ── Risk ───────────────────────────────────────────────────────────
MAX_TRADE_PERCENT=0.20
STOP_LOSS_PERCENT=0.02
TAKE_PROFIT_PERCENT=0.04
MIN_CONFIDENCE=60
HIGH_RISK_MIN_CONFIDENCE=80

# ── Exchange (Bybit) ───────────────────────────────────────────────
BYBIT_API_KEY=your_bybit_api_key
BYBIT_SECRET=your_bybit_secret
TESTNET=true

# ── AI (Groq) ──────────────────────────────────────────────────────
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile

# ── Telegram ───────────────────────────────────────────────────────
TELEGRAM_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# ── Phase 2: Enhanced Analysis ─────────────────────────────────────
NEWS_API_KEY=your_newsapi_key        # newsapi.org — free tier
GOOGLE_AI_KEY=your_google_ai_key    # aistudio.google.com — free tier
GOOGLE_AI_MODEL=gemma-3-27b-it
DASHBOARD_URL=https://your-https-url # Required for Telegram Mini App
DASHBOARD_PORT=5000
SENTIMENT_TTL=3600
MACRO_TTL=900
```

### Where to get API keys

| Key | Source | Cost |
|---|---|---|
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) | Free |
| `BYBIT_API_KEY` | Bybit → Profile → API Management | Free |
| `TELEGRAM_TOKEN` | Telegram → `@BotFather` → `/newbot` | Free |
| `TELEGRAM_CHAT_ID` | Telegram → `@userinfobot` → `/start` | Free |
| `NEWS_API_KEY` | [newsapi.org](https://newsapi.org) | Free (100 req/day) |
| `GOOGLE_AI_KEY` | [aistudio.google.com](https://aistudio.google.com) | Free |

---

## Telegram Commands

| Command | Description |
|---|---|
| `/status` | Portfolio balance, P&L, win rate, open positions |
| `/prices` | Live price, RSI, funding rate for all symbols |
| `/analyze` | Force AI analysis on all symbols right now |
| `/macro` | Fear & Greed index + BTC on-chain stats |
| `/sentiment` | News/Reddit sentiment score per symbol |
| `/dashboard` | Open web dashboard as Telegram Mini App |
| `/help` | Full command list |

---

## Web Dashboard

Run `python dashboard.py` and open `http://localhost:5000`

**Panels:**
- Portfolio summary — balance, P&L, win rate, total trades
- Fear & Greed gauge + BTC on-chain stats
- Sentiment score with urgency and top headlines
- Live prices with RSI, 24h change, funding rate, session
- Open positions with entry price, stop-loss, take-profit
- Trade history (last 20 trades)
- Backtesting engine — symbol, timeframe, capital input, equity curve chart

### Telegram Mini App

To embed the dashboard inside Telegram:

1. Get an HTTPS URL for your server:
   ```bash
   # Tailscale (recommended — stays on your network)
   tailscale serve https / proxy 5000

   # or ngrok (public)
   ngrok http 5000
   ```

2. Set `DASHBOARD_URL` in `.env` to that HTTPS URL

3. Restart the bot — a **📊 Dashboard** button will appear in the Telegram chat input bar

---

## Backtesting

The backtesting engine replays historical OHLCV data using the same indicator set as the live bot.

**Entry signal:** RSI < 45 AND MACD crosses above 0 AND price > SMA20  
**Exit signal:** RSI > 68 OR price drops 1.5% below SMA20  
**Hard exits:** Stop-loss (2%) and take-profit (4%)

**Available timeframes:**

| Timeframe | History covered (2000 candles) |
|---|---|
| 15m | ~20 days |
| 30m | ~41 days |
| 1h | ~83 days |
| 4h | ~333 days |
| 1d | ~2000 days |

Run via the dashboard UI or directly:

```python
from backtest import run_backtest
result = run_backtest("BTC/USDT", "4h", initial_capital=100)
print(result["metrics"])
```

---

## Docker

```bash
# Build and run
docker compose up -d

# View logs
docker logs -f trade_bot
```

> **Note:** The Dockerfile currently runs `main.py` only. To also run the dashboard, update `docker-compose.yml` to add a second service pointing to `dashboard.py`.

---

## Running on Google Colab

See [COLAB_GUIDE.md](COLAB_GUIDE.md) for a step-by-step guide to running the bot in a free cloud Jupyter environment.

---

## Architecture

```
main.py (scan loop every 15 min)
    │
    ├── data.py          ← Bybit OHLCV + indicators + funding rate
    ├── sentiment.py     ← NewsAPI + Reddit → Groq sentiment score
    ├── macro.py         ← Fear & Greed + mempool.space on-chain data
    ├── chart_analysis.py← mplfinance chart → Gemma 4 pattern description
    │
    ├── agent.py         ← Groq LLaMA: all context → BUY/SELL/HOLD
    ├── risk.py          ← Position size, safety gates
    ├── executor.py      ← Paper trade execution, portfolio.json
    └── telegram_bot.py  ← Commands + notifications + Mini App button

dashboard.py (Flask, independent process)
    └── /api/portfolio   /api/prices   /api/macro
        /api/sentiment   /api/backtest /api/backtest/all
```

---

## Risk Disclaimer

This software is for educational and paper trading purposes. Cryptocurrency trading involves substantial risk of loss. Never trade with capital you cannot afford to lose. The AI agent makes probabilistic decisions — it can and will be wrong. Always validate in paper trading mode before enabling live trading.

Live trading requires setting `PAPER_TRADING=false` and a Bybit API key with **trade permissions only** (never enable withdrawal permissions for a bot).
