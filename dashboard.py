"""
Phase 2 Web Dashboard — run independently of main.py:

    python dashboard.py

Then open http://localhost:5000 in your browser.
"""

import threading
from flask import Flask, jsonify, render_template, request

from config import SYMBOLS, TIMEFRAMES, DASHBOARD_PORT, STARTING_BALANCE
from executor import load_portfolio
from data import get_market_data
from macro import get_macro_context
from sentiment import get_sentiment
from backtest import run_backtest, run_all_backtests

app = Flask(__name__)

# ── Simple in-process caches (avoids hammering APIs on every page refresh) ───
_macro_cache:     dict = {"data": None}
_sentiment_cache: dict = {}
_macro_lock     = threading.Lock()
_sentiment_lock = threading.Lock()


def _macro() -> dict:
    with _macro_lock:
        if _macro_cache["data"] is None:
            _macro_cache["data"] = get_macro_context()
        return _macro_cache["data"]


def _sentiment(symbol: str) -> dict:
    with _sentiment_lock:
        if symbol not in _sentiment_cache:
            _sentiment_cache[symbol] = get_sentiment(symbol)
        return _sentiment_cache[symbol]


# ── Page ──────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("dashboard.html", symbols=SYMBOLS, timeframes=TIMEFRAMES)


# ── API endpoints ─────────────────────────────────────────────────────────────

@app.route("/api/portfolio")
def api_portfolio():
    portfolio = load_portfolio()
    starting  = portfolio.get("starting_balance", STARTING_BALANCE)
    cash      = portfolio["cash"]
    pnl       = round(cash - starting, 4)
    pnl_pct   = round(pnl / starting * 100, 2) if starting else 0.0
    total     = portfolio.get("total_trades", 0)
    wins      = portfolio.get("winning_trades", 0)
    win_rate  = round(wins / total * 100, 2) if total > 0 else 0.0

    return jsonify({
        "cash":             round(cash, 4),
        "starting_balance": starting,
        "pnl":              pnl,
        "pnl_pct":          pnl_pct,
        "total_trades":     total,
        "winning_trades":   wins,
        "win_rate":         win_rate,
        "positions":        portfolio.get("positions", {}),
        "trade_log":        portfolio.get("trade_log", [])[-50:],
    })


@app.route("/api/prices")
def api_prices():
    results = []
    for symbol in SYMBOLS:
        try:
            md = get_market_data(symbol, [TIMEFRAMES[-1]])
            if md:
                primary = list(md["timeframes"].values())[0]
                results.append({
                    "symbol":       symbol,
                    "price":        md["price"],
                    "change_24h":   md["change_24h"],
                    "volume":       round(md["volume"], 2),
                    "rsi":          primary["rsi"],
                    "sessions":     md["sessions"],
                    "funding_rate": md.get("funding_rate", {"rate": 0.0, "bias": "NEUTRAL"}),
                })
            else:
                results.append({"symbol": symbol, "error": "No data — symbol may not be available on this exchange"})
        except Exception as e:
            results.append({"symbol": symbol, "error": str(e)})
    return jsonify(results)


@app.route("/api/macro")
def api_macro():
    data = get_macro_context()
    _macro_cache["data"] = data
    return jsonify(data)


@app.route("/api/sentiment")
def api_sentiment():
    symbol = request.args.get("symbol", SYMBOLS[0])
    if symbol not in SYMBOLS:
        return jsonify({"error": "unknown symbol"}), 400
    data = get_sentiment(symbol)
    _sentiment_cache[symbol] = data
    return jsonify(data)


@app.route("/api/backtest")
def api_backtest():
    symbol    = request.args.get("symbol", "BTC/USDT")
    timeframe = request.args.get("timeframe", "1h")
    capital   = float(request.args.get("capital", 100.0))
    try:
        result = run_backtest(symbol, timeframe, initial_capital=capital)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/backtest/all")
def api_backtest_all():
    timeframe = request.args.get("timeframe", "1h")
    try:
        results = run_all_backtests(SYMBOLS, timeframe)
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print(f"🌐 Dashboard running at http://localhost:{DASHBOARD_PORT}")
    app.run(host="0.0.0.0", port=DASHBOARD_PORT, debug=False)
