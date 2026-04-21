import json
from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL

SYSTEM_PROMPT = """You are an expert cryptocurrency trading analyst with 10+ years of experience.
Your primary goal is CAPITAL PRESERVATION first, profit second.

You will receive multi-timeframe market data, news/social sentiment, macro context (Fear & Greed,
on-chain metrics), and optionally a Gemma 4 chart pattern description. Use ALL available context.

Rules:
- Look for confluence across ALL timeframes — a signal on 2+ timeframes carries far more weight
- Only recommend BUY when 2+ timeframes show bullish confluence (RSI < 45 + bullish MACD + price above key MAs)
- Only recommend SELL when there is an open long position AND 2+ timeframes show bearish confluence
- Default to HOLD when signals are mixed or only appear on one timeframe
- Sentiment score < -50 is strongly bearish — avoid BUY even on bullish technicals
- Sentiment score > 50 with bullish technicals increases conviction
- Fear & Greed < 20 (Extreme Fear) = potential contrarian buy opportunity; > 80 (Extreme Greed) = caution
- Active sessions matter: London/New York overlap (13:00-17:00 UTC) has highest liquidity
- Asia session (00:00-09:00 UTC): lower volume, fakeouts more common — require higher confidence
- Minimum confidence for any action: 60%. Below this, always return HOLD.
- HIGH risk trades require 80%+ confidence
- RSI < 30 = oversold, RSI > 70 = overbought
- MACD diff crossing zero = momentum shift signal
- Chart patterns (triangles, double tops, flags) from image analysis add conviction when they align
- Funding rate > +0.05% = longs crowded → lean BEARISH (price likely to mean-revert down)
- Funding rate < -0.05% = shorts crowded → lean BULLISH (short squeeze likely)
- Funding rate near 0 = market neutral — trust technicals more heavily
- Never BUY into a funding rate > +0.1% without 80%+ confidence from other signals

Respond ONLY with valid JSON. No markdown, no extra text:
{
  "action": "BUY" or "SELL" or "HOLD",
  "confidence": <integer 0-100>,
  "reasoning": "<plain English, under 150 words>",
  "risk_level": "LOW" or "MEDIUM" or "HIGH"
}"""


class AITradeAgent:
    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)
        self.trade_history: list[dict] = []

    def decide(self, market_data: dict) -> dict:
        prompt = self._build_prompt(market_data)
        try:
            response = self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
                temperature=0.1,
                max_tokens=350,
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            decision = json.loads(raw)
            assert decision['action'] in ('BUY', 'SELL', 'HOLD')
            assert 0 <= int(decision['confidence']) <= 100
            assert decision['risk_level'] in ('LOW', 'MEDIUM', 'HIGH')
            decision['confidence'] = int(decision['confidence'])
            return decision
        except Exception as e:
            print(f"Agent error: {e}")
            return {
                "action":     "HOLD",
                "confidence": 0,
                "reasoning":  f"Agent error — defaulting to HOLD. ({e})",
                "risk_level": "HIGH",
            }

    def log_trade(self, trade: dict):
        self.trade_history.append(trade)
        self.trade_history = self.trade_history[-5:]

    def _build_prompt(self, md: dict) -> str:
        price    = md['price']
        sessions = ', '.join(md['sessions']) if md['sessions'] else 'Off-hours'

        # ── Timeframe analysis ─────────────────────────────────────────────────
        tf_lines = []
        for tf, d in md['timeframes'].items():
            macd_trend = (
                "bullish cross" if d['macd_diff'] > 0 and d['macd_diff'] > d['prev_macd_diff'] else
                "bearish cross" if d['macd_diff'] < 0 and d['macd_diff'] < d['prev_macd_diff'] else
                "neutral"
            )
            bb_pos = (
                "near upper" if price >= d['bb_upper'] * 0.995 else
                "near lower" if price <= d['bb_lower'] * 1.005 else
                "mid-band"
            )
            ma_pos = "above all MAs" if price > d['sma20'] > d['sma50'] > d['sma200'] else \
                     "above SMA20/50" if price > d['sma20'] > d['sma50'] else "mixed/below"
            tf_lines.append(
                f"  {tf:>4}: RSI {d['rsi']:5.1f} | MACD {macd_trend:<14} | {ma_pos:<16} | BB {bb_pos}"
            )

        # ── Funding rate section ───────────────────────────────────────────────
        funding_lines = ""
        fr = md.get("funding_rate")
        if fr:
            rate = fr.get("rate", 0.0)
            bias = fr.get("bias", "NEUTRAL")
            sign = "+" if rate >= 0 else ""
            funding_lines = f"\nFunding Rate: {sign}{rate}% | Bias: {bias}\n"

        # ── Sentiment section ──────────────────────────────────────────────────
        sentiment_lines = ""
        sentiment = md.get("sentiment")
        if sentiment:
            score   = sentiment.get("score", 0)
            sign    = "+" if score >= 0 else ""
            urgency = sentiment.get("urgency", "LOW")
            summary = sentiment.get("summary", "")
            sentiment_lines = (
                f"\nSentiment: {sign}{score}/100 | Urgency: {urgency}\n"
                f"  {summary}\n"
            )

        # ── Macro section ──────────────────────────────────────────────────────
        macro_lines = ""
        macro = md.get("macro")
        if macro:
            fg = macro.get("fear_greed", {})
            onchain = macro.get("onchain", {})
            macro_lines = (
                f"\nFear & Greed: {fg.get('value', 50)} — {fg.get('classification', 'Neutral')}\n"
            )
            if onchain:
                macro_lines += (
                    f"BTC On-Chain: Hash Rate {onchain.get('hash_rate_eh', 0)} EH/s | "
                    f"Mempool {onchain.get('mempool_size', 0):,} tx | "
                    f"24h Tx {onchain.get('tx_24h', 0):,}\n"
                )

        # ── Chart pattern section ──────────────────────────────────────────────
        chart_lines = ""
        chart_pattern = md.get("chart_pattern")
        if chart_pattern:
            chart_lines = f"\nGemma Chart Analysis:\n  {chart_pattern}\n"

        # ── Trade history ──────────────────────────────────────────────────────
        history_text = ""
        if self.trade_history:
            history_text = "\nRecent trades:\n"
            for t in self.trade_history:
                history_text += f"  {t.get('symbol','?')} {t['action']} @ ${t['price']:,.4f}: {t['reasoning'][:60]}\n"

        return (
            f"Asset: {md['symbol']} | Price: ${price:,.4f} | 24h: {md['change_24h']}%\n"
            f"Active Sessions: {sessions}\n\n"
            f"Timeframe Analysis:\n"
            + "\n".join(tf_lines)
            + funding_lines
            + sentiment_lines
            + macro_lines
            + chart_lines
            + f"\n{history_text}\nDecision?"
        )
