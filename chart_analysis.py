import io
import pandas as pd
import mplfinance as mpf
from config import GOOGLE_AI_KEY, GOOGLE_AI_MODEL


def _render_chart_bytes(df: pd.DataFrame, symbol: str, n_candles: int = 100) -> bytes:
    """Render the last n_candles as a candlestick PNG and return raw bytes."""
    chart_df = (
        df.set_index("timestamp")
        .tail(n_candles)[["open", "high", "low", "close", "volume"]]
        .copy()
    )
    chart_df.index = pd.DatetimeIndex(chart_df.index)

    buf = io.BytesIO()
    mpf.plot(
        chart_df,
        type="candle",
        style="charles",
        title=f"{symbol}",
        volume=True,
        savefig=dict(fname=buf, dpi=80, bbox_inches="tight"),
    )
    buf.seek(0)
    return buf.read()


def analyze_chart(df: pd.DataFrame, symbol: str) -> str:
    """
    Generate a candlestick chart from OHLCV DataFrame and ask Gemma 4
    (via Google AI Studio) to describe visible patterns.

    Args:
        df     : DataFrame with columns timestamp/open/high/low/close/volume
        symbol : e.g. "BTC/USDT" (used in chart title)

    Returns:
        A plain-text description of the chart pattern (under 80 words),
        or an informational string if GOOGLE_AI_KEY is not set.
    """
    if not GOOGLE_AI_KEY:
        return "Chart analysis unavailable — set GOOGLE_AI_KEY in .env"

    try:
        import PIL.Image
        import google.generativeai as genai

        genai.configure(api_key=GOOGLE_AI_KEY)
        model = genai.GenerativeModel(GOOGLE_AI_MODEL)

        img_bytes = _render_chart_bytes(df, symbol)
        img = PIL.Image.open(io.BytesIO(img_bytes))

        response = model.generate_content(
            [
                (
                    "You are a professional technical chart analyst. "
                    "Looking at this candlestick chart, describe in under 80 words: "
                    "the current trend direction, any key chart patterns visible "
                    "(triangles, flags, double tops/bottoms, head & shoulders, wedges), "
                    "key support and resistance levels, and any notable divergences. "
                    "Be specific about price levels if visible."
                ),
                img,
            ]
        )
        return response.text.strip()
    except Exception as e:
        return f"Chart analysis error: {e}"
