import ccxt
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator
from ta.volatility import BollingerBands

from config import (SYMBOL, TIMEFRAME, CANDLE_LIMIT,
                    BINANCE_API_KEY, BINANCE_SECRET)


def get_market_data() -> dict | None:
    try:
        exchange = ccxt.binance({
            'apiKey': BINANCE_API_KEY,
            'secret': BINANCE_SECRET,
            'enableRateLimit': True,
        })

        ohlcv = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, limit=CANDLE_LIMIT)
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

        close = df['close']

        # RSI
        df['rsi'] = RSIIndicator(close=close, window=14).rsi()

        # MACD
        macd_ind = MACD(close=close)
        df['macd']        = macd_ind.macd()
        df['macd_signal'] = macd_ind.macd_signal()
        df['macd_diff']   = macd_ind.macd_diff()

        # Moving averages
        df['sma20']  = SMAIndicator(close=close, window=20).sma_indicator()
        df['sma50']  = SMAIndicator(close=close, window=50).sma_indicator()
        df['sma200'] = SMAIndicator(close=close, window=200).sma_indicator()

        # Bollinger Bands
        bb = BollingerBands(close=close)
        df['bb_upper'] = bb.bollinger_hband()
        df['bb_lower'] = bb.bollinger_lband()
        df['bb_mid']   = bb.bollinger_mavg()

        latest = df.iloc[-1]
        prev   = df.iloc[-2]

        ticker = exchange.fetch_ticker(SYMBOL)
        change_24h = round(float(ticker.get('percentage') or 0.0), 2)

        return {
            'symbol':       SYMBOL,
            'price':        float(latest['close']),
            'open':         float(latest['open']),
            'high':         float(latest['high']),
            'low':          float(latest['low']),
            'volume':       float(latest['volume']),
            'rsi':          round(float(latest['rsi']), 2),
            'macd':         round(float(latest['macd']), 4),
            'macd_signal':  round(float(latest['macd_signal']), 4),
            'macd_diff':    round(float(latest['macd_diff']), 4),
            'prev_macd_diff': round(float(prev['macd_diff']), 4),
            'sma20':        round(float(latest['sma20']), 2),
            'sma50':        round(float(latest['sma50']), 2),
            'sma200':       round(float(latest['sma200']), 2),
            'bb_upper':     round(float(latest['bb_upper']), 2),
            'bb_lower':     round(float(latest['bb_lower']), 2),
            'bb_mid':       round(float(latest['bb_mid']), 2),
            'change_24h':   change_24h,
            'timeframe':    TIMEFRAME,
        }

    except Exception as e:
        print(f"Error fetching market data: {e}")
        return None
