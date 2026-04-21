import ccxt
import pandas as pd
from datetime import datetime, timezone
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator
from ta.volatility import BollingerBands

from config import CANDLE_LIMIT

_exchange    = None
_fr_exchange = None   # separate instance for perpetual funding rates

SESSION_WINDOWS = [
    ('Asia',     0,  9),
    ('London',   8, 17),
    ('New York', 13, 22),
]


def _get_exchange():
    global _exchange
    if _exchange is None:
        _exchange = ccxt.bybit({'enableRateLimit': True})
    return _exchange


def _get_fr_exchange():
    """Separate exchange instance pointed at Bybit linear perpetuals."""
    global _fr_exchange
    if _fr_exchange is None:
        _fr_exchange = ccxt.bybit({
            'enableRateLimit': True,
            'options': {'defaultType': 'swap'},
        })
    return _fr_exchange


def get_sessions() -> list[str]:
    hour = datetime.now(timezone.utc).hour
    active = [name for name, start, end in SESSION_WINDOWS if start <= hour < end]
    return active or ['Off-hours']


def _fetch_indicators(symbol: str, timeframe: str) -> dict | None:
    try:
        exchange = _get_exchange()
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=CANDLE_LIMIT)
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        close = df['close']

        df['rsi']         = RSIIndicator(close=close, window=14).rsi()
        macd_ind          = MACD(close=close)
        df['macd']        = macd_ind.macd()
        df['macd_signal'] = macd_ind.macd_signal()
        df['macd_diff']   = macd_ind.macd_diff()
        df['sma20']       = SMAIndicator(close=close, window=20).sma_indicator()
        df['sma50']       = SMAIndicator(close=close, window=50).sma_indicator()
        df['sma200']      = SMAIndicator(close=close, window=200).sma_indicator()
        bb                = BollingerBands(close=close)
        df['bb_upper']    = bb.bollinger_hband()
        df['bb_lower']    = bb.bollinger_lband()
        df['bb_mid']      = bb.bollinger_mavg()

        l, p = df.iloc[-1], df.iloc[-2]
        return {
            'rsi':            round(float(l['rsi']), 2),
            'macd_diff':      round(float(l['macd_diff']), 6),
            'prev_macd_diff': round(float(p['macd_diff']), 6),
            'macd':           round(float(l['macd']), 6),
            'macd_signal':    round(float(l['macd_signal']), 6),
            'sma20':          round(float(l['sma20']), 4),
            'sma50':          round(float(l['sma50']), 4),
            'sma200':         round(float(l['sma200']), 4),
            'bb_upper':       round(float(l['bb_upper']), 4),
            'bb_lower':       round(float(l['bb_lower']), 4),
            'bb_mid':         round(float(l['bb_mid']), 4),
        }
    except Exception as e:
        print(f"  [{symbol} {timeframe}] fetch error: {e}")
        return None


def get_funding_rate(symbol: str) -> dict:
    """
    Fetch the current perpetual futures funding rate for a symbol.
    Uses the linear/swap market (e.g. BTC/USDT:USDT), not spot.
    Returns rate and bias signal. Gracefully returns neutral if unavailable.
    """
    try:
        exchange = _get_fr_exchange()
        # ccxt linear perpetual format: 'BTC/USDT' → 'BTC/USDT:USDT'
        perp_symbol = symbol if ':' in symbol else symbol.split('/')[0] + '/USDT:USDT'
        fr = exchange.fetch_funding_rate(perp_symbol)
        rate = float(fr.get('fundingRate') or 0.0)
        if rate > 0.0005:
            bias = 'BEARISH'    # longs paying heavily — crowded long
        elif rate > 0.0001:
            bias = 'MILD_BEARISH'
        elif rate < -0.0005:
            bias = 'BULLISH'    # shorts paying heavily — squeeze likely
        elif rate < -0.0001:
            bias = 'MILD_BULLISH'
        else:
            bias = 'NEUTRAL'
        return {
            'rate':  round(rate * 100, 4),   # as percentage
            'bias':  bias,
        }
    except Exception:
        return {'rate': 0.0, 'bias': 'NEUTRAL'}


def get_market_data(symbol: str, timeframes: list[str]) -> dict | None:
    try:
        exchange   = _get_exchange()
        ticker     = exchange.fetch_ticker(symbol)
        price      = float(ticker['last'])
        change_24h = round(float(ticker.get('percentage') or 0.0), 2)
        volume     = float(ticker.get('baseVolume') or 0.0)

        tf_data = {}
        for tf in timeframes:
            data = _fetch_indicators(symbol, tf)
            if data:
                tf_data[tf] = data

        if not tf_data:
            return None

        return {
            'symbol':       symbol,
            'price':        price,
            'change_24h':   change_24h,
            'volume':       volume,
            'timeframes':   tf_data,
            'sessions':     get_sessions(),
            'funding_rate': get_funding_rate(symbol),
        }
    except Exception as e:
        print(f"Error fetching {symbol}: {e}")
        return None


def has_signal(md: dict) -> bool:
    """Returns True if any timeframe shows a potentially tradeable condition."""
    for d in md['timeframes'].values():
        rsi  = d['rsi']
        diff = d['macd_diff']
        prev = d['prev_macd_diff']
        if rsi < 40 or rsi > 65:
            return True
        if (diff > 0 and prev <= 0) or (diff < 0 and prev >= 0):
            return True
    return False
