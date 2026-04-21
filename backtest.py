"""
Backtesting engine for the crypto trading bot.

Uses Bybit public OHLCV data (no auth required) with the same indicator set
as data.py: RSI(14), MACD, SMA20/50/200, Bollinger Bands.

Entry / exit rules mirror the live signal logic:
  BUY  : RSI < 40  AND  MACD diff crosses above 0  AND  price > SMA20
  SELL : RSI > 68  OR   price < SMA20 * 0.985
       + stop_loss (2%)  and  take_profit (4%) hard exits
"""

import ccxt
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator
from ta.volatility import BollingerBands

from config import STOP_LOSS_PERCENT, TAKE_PROFIT_PERCENT, MAX_TRADE_PERCENT

BACKTEST_LIMIT = 2000
_bt_exchange = None


def _get_exchange():
    global _bt_exchange
    if _bt_exchange is None:
        _bt_exchange = ccxt.bybit({"enableRateLimit": True})
    return _bt_exchange


def _fetch_ohlcv(symbol: str, timeframe: str) -> pd.DataFrame:
    exchange = _get_exchange()
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=BACKTEST_LIMIT)
    df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    return df


def _add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    close = df["close"]

    df["rsi"] = RSIIndicator(close=close, window=14).rsi()

    macd_ind = MACD(close=close)
    df["macd"] = macd_ind.macd()
    df["macd_signal"] = macd_ind.macd_signal()
    df["macd_diff"] = macd_ind.macd_diff()

    df["sma20"] = SMAIndicator(close=close, window=20).sma_indicator()
    df["sma50"] = SMAIndicator(close=close, window=50).sma_indicator()
    df["sma200"] = SMAIndicator(close=close, window=200).sma_indicator()

    bb = BollingerBands(close=close)
    df["bb_upper"] = bb.bollinger_hband()
    df["bb_lower"] = bb.bollinger_lband()
    df["bb_mid"] = bb.bollinger_mavg()

    return df.dropna().reset_index(drop=True)


def _downsample(equity_curve: list, max_points: int = 200) -> list:
    """Return at most max_points evenly spaced points from equity_curve."""
    n = len(equity_curve)
    if n <= max_points:
        return equity_curve
    step = n / max_points
    return [equity_curve[int(i * step)] for i in range(max_points)]


def run_backtest(symbol: str, timeframe: str, initial_capital: float = 100.0) -> dict:
    """
    Run a backtest for *symbol* on *timeframe*.

    Returns a dict with keys:
        metrics   – summary statistics
        trades    – last 50 closed trades
        equity_curve – list of {time, equity} dicts (max 200 points)
    """
    df = _fetch_ohlcv(symbol, timeframe)
    df = _add_indicators(df)

    capital = initial_capital
    position = None          # dict when in a trade
    trades = []
    equity_list = []         # (timestamp_str, equity) at each bar
    max_equity = capital
    max_drawdown = 0.0

    stop_loss_pct = STOP_LOSS_PERCENT      # 0.02
    take_profit_pct = TAKE_PROFIT_PERCENT  # 0.04
    position_pct = MAX_TRADE_PERCENT       # 0.20

    for i in range(1, len(df)):
        row = df.iloc[i]
        prev = df.iloc[i - 1]

        price = float(row["close"])
        rsi = float(row["rsi"])
        macd_diff = float(row["macd_diff"])
        prev_macd_diff = float(prev["macd_diff"])
        sma20 = float(row["sma20"])
        ts = row["timestamp"].isoformat()

        # ── current equity (cash + open position mark-to-market) ──────────
        if position is not None:
            open_value = position["quantity"] * price
            current_equity = capital + open_value
        else:
            current_equity = capital

        equity_list.append({"time": ts, "equity": round(current_equity, 4)})

        # ── max drawdown tracking ─────────────────────────────────────────
        if current_equity > max_equity:
            max_equity = current_equity
        drawdown = (max_equity - current_equity) / max_equity * 100
        if drawdown > max_drawdown:
            max_drawdown = drawdown

        # ── check stop-loss / take-profit first ──────────────────────────
        if position is not None:
            hit_sl = price <= position["stop_loss"]
            hit_tp = price >= position["take_profit"]
            if hit_sl or hit_tp:
                proceeds = position["quantity"] * price
                pnl = proceeds - position["size"]
                pnl_pct = pnl / position["size"] * 100
                capital += proceeds
                trades.append(
                    {
                        "symbol": symbol,
                        "entry_price": round(position["entry_price"], 6),
                        "exit_price": round(price, 6),
                        "entry_time": position["entry_time"],
                        "exit_time": ts,
                        "pnl": round(pnl, 4),
                        "pnl_pct": round(pnl_pct, 2),
                        "trigger": "STOP_LOSS" if hit_sl else "TAKE_PROFIT",
                    }
                )
                position = None
                continue

        # ── SELL signal (only if in position) ────────────────────────────
        if position is not None:
            sell_signal = rsi > 68 or price < sma20 * 0.985
            if sell_signal:
                proceeds = position["quantity"] * price
                pnl = proceeds - position["size"]
                pnl_pct = pnl / position["size"] * 100
                capital += proceeds
                trades.append(
                    {
                        "symbol": symbol,
                        "entry_price": round(position["entry_price"], 6),
                        "exit_price": round(price, 6),
                        "entry_time": position["entry_time"],
                        "exit_time": ts,
                        "pnl": round(pnl, 4),
                        "pnl_pct": round(pnl_pct, 2),
                        "trigger": "SIGNAL",
                    }
                )
                position = None

        # ── BUY signal (only if flat) ─────────────────────────────────────
        if position is None:
            macd_cross = macd_diff > 0 and prev_macd_diff <= 0
            buy_signal = rsi < 45 and macd_cross and price > sma20
            if buy_signal and capital > 0:
                size = capital * position_pct
                quantity = size / price
                capital -= size
                position = {
                    "entry_price": price,
                    "entry_time": ts,
                    "quantity": quantity,
                    "size": size,
                    "stop_loss": price * (1 - stop_loss_pct),
                    "take_profit": price * (1 + take_profit_pct),
                }

    # ── close any open position at last bar price ─────────────────────────
    if position is not None:
        last_price = float(df.iloc[-1]["close"])
        proceeds = position["quantity"] * last_price
        pnl = proceeds - position["size"]
        pnl_pct = pnl / position["size"] * 100
        capital += proceeds
        trades.append(
            {
                "symbol": symbol,
                "entry_price": round(position["entry_price"], 6),
                "exit_price": round(last_price, 6),
                "entry_time": position["entry_time"],
                "exit_time": df.iloc[-1]["timestamp"].isoformat(),
                "pnl": round(pnl, 4),
                "pnl_pct": round(pnl_pct, 2),
                "trigger": "END_OF_DATA",
            }
        )

    final_capital = round(capital, 4)
    total_pnl = round(final_capital - initial_capital, 4)
    total_pnl_pct = round(total_pnl / initial_capital * 100, 2)
    total_trades = len(trades)
    winning_trades = sum(1 for t in trades if t["pnl"] > 0)
    win_rate = round(winning_trades / total_trades * 100, 2) if total_trades > 0 else 0.0
    pnl_values = [t["pnl"] for t in trades]
    avg_pnl = round(sum(pnl_values) / total_trades, 4) if total_trades > 0 else 0.0
    best_trade = round(max(pnl_values), 4) if pnl_values else 0.0
    worst_trade = round(min(pnl_values), 4) if pnl_values else 0.0

    return {
        "metrics": {
            "symbol": symbol,
            "timeframe": timeframe,
            "initial_capital": initial_capital,
            "final_capital": final_capital,
            "total_pnl": total_pnl,
            "total_pnl_pct": total_pnl_pct,
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "win_rate": win_rate,
            "avg_pnl": avg_pnl,
            "best_trade": best_trade,
            "worst_trade": worst_trade,
            "max_drawdown": round(max_drawdown, 2),
        },
        "trades": trades[-50:],
        "equity_curve": _downsample(equity_list, 200),
    }


def run_all_backtests(symbols: list, timeframe: str = "1h") -> list:
    """Run backtest for every symbol and return a list of metrics dicts."""
    results = []
    for symbol in symbols:
        try:
            result = run_backtest(symbol, timeframe)
            results.append(result["metrics"])
        except Exception as e:
            results.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "error": str(e),
                    "initial_capital": 100.0,
                    "final_capital": 100.0,
                    "total_pnl": 0.0,
                    "total_pnl_pct": 0.0,
                    "total_trades": 0,
                    "winning_trades": 0,
                    "win_rate": 0.0,
                    "avg_pnl": 0.0,
                    "best_trade": 0.0,
                    "worst_trade": 0.0,
                    "max_drawdown": 0.0,
                }
            )
    return results
