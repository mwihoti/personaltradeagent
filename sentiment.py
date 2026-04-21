import json
import requests
from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL, NEWS_API_KEY

CRYPTO_SUBREDDITS = ["CryptoCurrency", "Bitcoin", "ethtrader", "solana"]


def _fetch_news_headlines(coin: str, max_articles: int = 5) -> list[str]:
    if not NEWS_API_KEY:
        return []
    try:
        resp = requests.get(
            "https://newsapi.org/v2/everything",
            params={
                "q": f"{coin} cryptocurrency",
                "sortBy": "publishedAt",
                "pageSize": max_articles,
                "language": "en",
                "apiKey": NEWS_API_KEY,
            },
            timeout=10,
        )
        return [a["title"] for a in resp.json().get("articles", []) if a.get("title")]
    except Exception:
        return []


def _fetch_reddit_titles(subreddit: str = "CryptoCurrency", limit: int = 8) -> list[str]:
    try:
        resp = requests.get(
            f"https://www.reddit.com/r/{subreddit}/hot.json?limit={limit}",
            headers={"User-Agent": "trade-bot/2.0 (phase2)"},
            timeout=10,
        )
        posts = resp.json().get("data", {}).get("children", [])
        return [p["data"]["title"] for p in posts if p.get("data", {}).get("title")]
    except Exception:
        return []


def get_sentiment(symbol: str) -> dict:
    """
    Fetch and score news + Reddit sentiment for a trading symbol.

    Returns:
        score    : int  (-100 = extremely bearish, +100 = extremely bullish)
        summary  : str  (60-word plain-English summary)
        urgency  : str  (LOW | MEDIUM | HIGH)
        headlines: list (up to 5 raw headlines used)
    """
    coin = symbol.split("/")[0]

    headlines: list[str] = []
    headlines += _fetch_news_headlines(coin, max_articles=5)
    headlines += _fetch_reddit_titles("CryptoCurrency", limit=6)

    if not headlines:
        return {
            "score": 0,
            "summary": "No sentiment data available — NEWS_API_KEY may not be set.",
            "urgency": "LOW",
            "headlines": [],
        }

    headlines_text = "\n".join(f"- {h}" for h in headlines[:10])

    try:
        client = Groq(api_key=GROQ_API_KEY)
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a crypto market sentiment analyst. "
                        "Analyze headlines and return ONLY valid JSON — no markdown, no extra text."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Analyze these {coin} news/social headlines for market sentiment.\n\n"
                        f"{headlines_text}\n\n"
                        "Return exactly:\n"
                        '{"score": <integer -100 to 100>, '
                        '"summary": "<60 words max plain English>", '
                        '"urgency": "LOW" or "MEDIUM" or "HIGH"}'
                    ),
                },
            ],
            temperature=0.1,
            max_tokens=200,
        )
        raw = resp.choices[0].message.content.strip()
        if "```" in raw:
            raw = raw.split("```")[1].lstrip("json").strip()
        result = json.loads(raw)
        result["headlines"] = headlines[:5]
        return result
    except Exception as e:
        return {
            "score": 0,
            "summary": f"Sentiment scoring error: {e}",
            "urgency": "LOW",
            "headlines": headlines[:3],
        }
