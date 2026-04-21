import os
from dotenv import load_dotenv

load_dotenv()

# Trading
SYMBOLS          = [s.strip() for s in os.getenv("SYMBOLS", "BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT,ADA/USDT,AVAX/USDT").split(",")]
CHECK_INTERVAL   = int(os.getenv("CHECK_INTERVAL", "900"))
PAPER_TRADING    = os.getenv("PAPER_TRADING", "true").lower() == "true"
STARTING_BALANCE = float(os.getenv("STARTING_BALANCE", "5.0"))
TIMEFRAMES       = [t.strip() for t in os.getenv("TIMEFRAMES", "15m,30m,1h").split(",")]
CANDLE_LIMIT     = int(os.getenv("CANDLE_LIMIT", "200"))

# Risk
MAX_TRADE_PERCENT        = float(os.getenv("MAX_TRADE_PERCENT", "0.20"))
STOP_LOSS_PERCENT        = float(os.getenv("STOP_LOSS_PERCENT", "0.02"))
TAKE_PROFIT_PERCENT      = float(os.getenv("TAKE_PROFIT_PERCENT", "0.04"))
MIN_CONFIDENCE           = int(os.getenv("MIN_CONFIDENCE", "60"))
HIGH_RISK_MIN_CONFIDENCE = int(os.getenv("HIGH_RISK_MIN_CONFIDENCE", "80"))

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
BYBIT_API_KEY = os.getenv("BYBIT_API_KEY", "")
BYBIT_SECRET  = os.getenv("BYBIT_SECRET", "")
TESTNET       = os.getenv("TESTNET", "true").lower() == "true"

# Telegram
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Model
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Phase 2 — Enhanced Analysis
NEWS_API_KEY    = os.getenv("NEWS_API_KEY", "")
GOOGLE_AI_KEY   = os.getenv("GOOGLE_AI_KEY", "")
GOOGLE_AI_MODEL = os.getenv("GOOGLE_AI_MODEL", "gemma-3-27b-it")
DASHBOARD_PORT  = int(os.getenv("DASHBOARD_PORT", "5000"))
DASHBOARD_URL   = os.getenv("DASHBOARD_URL", "")   # HTTPS URL for Telegram Mini App
SENTIMENT_TTL   = int(os.getenv("SENTIMENT_TTL", "3600"))
MACRO_TTL       = int(os.getenv("MACRO_TTL", "900"))
