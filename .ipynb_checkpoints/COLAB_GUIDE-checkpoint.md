# Running AI Trade Bot on Google Colab

A step-by-step guide to running the bot in a free cloud Jupyter environment.

---

## Prerequisites

- Google account
- All bot files ready (`main.py`, `config.py`, `data.py`, `agent.py`, `risk.py`, `executor.py`, `telegram_bot.py`)
- API keys for: Groq, Binance, Telegram

---

## Step 1 — Open Google Colab

Go to [colab.research.google.com](https://colab.research.google.com) and click **New notebook**.

Rename it to `trade_bot.ipynb` by clicking the title at the top.

---

## Step 2 — Add Your API Keys (Secrets)

Never paste API keys directly into cells — use Colab's built-in Secrets manager.

1. Click the **key icon (🔑)** in the left sidebar
2. Click **Add new secret** for each of the following:

| Secret Name | Where to get it |
|-------------|-----------------|
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) → API Keys |
| `BINANCE_API_KEY` | Binance → Profile → API Management |
| `BINANCE_SECRET` | Same page as above |
| `TELEGRAM_TOKEN` | Message `@BotFather` on Telegram → `/newbot` |
| `TELEGRAM_CHAT_ID` | Message `@userinfobot` on Telegram → `/start` |

3. Toggle **Notebook access** ON for each secret

---

## Step 3 — Install Dependencies

Create a new cell and run:

```python
!pip install groq ccxt pandas ta colorama python-dotenv requests python-binance -q
```

Wait for it to finish before moving to the next step.

---

## Step 4 — Upload Bot Files

Create a new cell and run:

```python
from google.colab import files

print("Select all your .py files:")
files.upload()
```

In the file picker, select all of these at once:
- `main.py`
- `config.py`
- `data.py`
- `agent.py`
- `risk.py`
- `executor.py`
- `telegram_bot.py`

Verify they uploaded:

```python
import os
py_files = [f for f in os.listdir('.') if f.endswith('.py')]
print("Uploaded files:", py_files)
```

---

## Step 5 — Load API Keys as Environment Variables

Create a new cell and run:

```python
import os
from google.colab import userdata

# API keys from Secrets
os.environ['GROQ_API_KEY']     = userdata.get('GROQ_API_KEY')
os.environ['BINANCE_API_KEY']  = userdata.get('BINANCE_API_KEY')
os.environ['BINANCE_SECRET']   = userdata.get('BINANCE_SECRET')
os.environ['TELEGRAM_TOKEN']   = userdata.get('TELEGRAM_TOKEN')
os.environ['TELEGRAM_CHAT_ID'] = userdata.get('TELEGRAM_CHAT_ID')

# Trading configuration
os.environ['PAPER_TRADING']    = 'true'   # KEEP TRUE until validated
os.environ['STARTING_BALANCE'] = '5.0'
os.environ['SYMBOL']           = 'BTC/USDT'
os.environ['CHECK_INTERVAL']   = '60'
os.environ['TIMEFRAME']        = '1h'
os.environ['GROQ_MODEL']       = 'llama-3.3-70b-versatile'

# Risk settings
os.environ['STOP_LOSS_PERCENT']   = '0.02'
os.environ['TAKE_PROFIT_PERCENT'] = '0.04'
os.environ['MIN_CONFIDENCE']      = '60'

print("✅ Environment variables loaded")
```

---

## Step 6 — Verify Market Data

Test that data fetching works before starting the full bot:

```python
from data import get_market_data

data = get_market_data()
if data:
    print(f"✅ Market data OK")
    print(f"   Price:  ${data['price']:,.2f}")
    print(f"   RSI:    {data['rsi']}")
    print(f"   24h:    {data['change_24h']}%")
else:
    print("❌ Failed to fetch market data — check Binance API keys")
```

---

## Step 7 — Verify AI Agent

Test that the Groq connection works:

```python
from agent import AITradeAgent
from data import get_market_data

agent = AITradeAgent()
data  = get_market_data()
decision = agent.decide(data)

print(f"✅ Agent OK")
print(f"   Action:     {decision['action']}")
print(f"   Confidence: {decision['confidence']}%")
print(f"   Risk:       {decision['risk_level']}")
print(f"   Reasoning:  {decision['reasoning']}")
```

---

## Step 8 — Verify Telegram

Send a test message to confirm your bot token and chat ID are correct:

```python
import requests, os

token   = os.environ['TELEGRAM_TOKEN']
chat_id = os.environ['TELEGRAM_CHAT_ID']

resp = requests.post(
    f"https://api.telegram.org/bot{token}/sendMessage",
    json={'chat_id': chat_id, 'text': '✅ Trade bot connected and ready!'}
)
print("Telegram status:", resp.json().get('ok'))
```

You should receive the message on Telegram immediately.

---

## Step 9 — Run the Bot

Run the bot in a background thread so the notebook stays interactive:

```python
import threading
from main import run_bot

t = threading.Thread(target=run_bot, daemon=True)
t.start()

print("🤖 Bot is running in the background")
print("Check the cell output above for live logs")
```

Logs will appear in the output of this cell as the bot runs each 60-second cycle.

---

## Step 10 — Keep the Session Alive

Colab disconnects after ~90 minutes of browser inactivity on the free tier.

**Browser keep-alive (while tab is open):**

Open browser DevTools with `F12` → go to the **Console** tab → paste and press Enter:

```javascript
function keepAlive() {
  document.querySelector("colab-toolbar-button#connect")?.click();
  console.log("Keep-alive ping:", new Date().toLocaleTimeString());
}
setInterval(keepAlive, 60000);
```

This clicks the connect button every 60 seconds, preventing idle disconnection.

> **Note:** This only works while your browser tab is open. If you close the browser, the session will eventually disconnect.

---

## Checking Portfolio State

At any time, run this in a new cell to see your current portfolio:

```python
from executor import print_portfolio_summary
portfolio, win_rate, total_pnl = print_portfolio_summary()
```

To see the raw portfolio JSON:

```python
import json
from executor import load_portfolio
print(json.dumps(load_portfolio(), indent=2))
```

---

## Stopping the Bot

To stop the bot cleanly, interrupt the runtime:

**Runtime → Interrupt execution** (or press the stop ■ button)

The bot will catch the `KeyboardInterrupt`, print a final portfolio summary, and send a Telegram notification before stopping.

---

## Switching to Live Trading

Only after consistent paper trading results (55%+ win rate over 50+ trades):

1. Change the environment variable:
   ```python
   os.environ['PAPER_TRADING'] = 'false'
   ```
2. Ensure your Binance API key has **trade permissions** enabled
3. Ensure **withdrawal permissions are OFF**
4. Restart the bot (re-run Step 9)

---

## Full Notebook Cell Order

For reference, your notebook should have cells in this order:

| # | Cell | Action |
|---|------|--------|
| 1 | Install dependencies | `!pip install ...` |
| 2 | Upload files | `files.upload()` |
| 3 | Verify uploads | `os.listdir('.')` |
| 4 | Load env vars | `os.environ[...] = userdata.get(...)` |
| 5 | Test market data | `get_market_data()` |
| 6 | Test AI agent | `agent.decide(data)` |
| 7 | Test Telegram | `requests.post(...)` |
| 8 | Run bot | `threading.Thread(target=run_bot).start()` |
| 9 | Keep-alive | DevTools console script |

---

## Limitations of Free Colab

| Limitation | Impact |
|------------|--------|
| ~90 min idle timeout | Bot stops if browser is idle |
| Session ends after ~12h | Bot stops; must manually restart |
| No persistent disk | `portfolio.json` lost on disconnect |
| Shared GPU/CPU resources | Occasional slowdowns |

### Saving portfolio.json to Google Drive

To persist portfolio state across sessions, add this after loading env vars:

```python
from google.colab import drive
drive.mount('/content/drive')

import os
os.chdir('/content/drive/MyDrive/trade_bot')  # create this folder in Drive first
```

This sets the working directory to Google Drive so `portfolio.json` survives session restarts.

---

## Recommended Upgrade Path

```
Colab Free (paper trading, testing)
    ↓
Colab Pro ($10/mo, longer sessions)
    ↓
VPS with systemd ($5/mo, 24/7, auto-restart)
```
