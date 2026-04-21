import requests


def get_fear_greed() -> dict:
    """Fear & Greed Index from Alternative.me (free, no key)."""
    try:
        data = requests.get(
            "https://api.alternative.me/fng/", timeout=10
        ).json()["data"][0]
        return {
            "value": int(data["value"]),
            "classification": data["value_classification"],
        }
    except Exception:
        return {"value": 50, "classification": "Neutral"}


def get_onchain_btc() -> dict:
    """
    Fetch BTC on-chain metrics from mempool.space (free, no key).

    Returns:
        hash_rate_eh : float  — network hash rate in EH/s
        mempool_size : int    — pending tx count
        tx_24h       : int    — confirmed tx in last 24h (blockchain.info)
        difficulty   : int    — current mining difficulty
    """
    metrics = {}

    # Hash rate from mempool.space — avgHashrate is in H/s
    try:
        hr = requests.get(
            "https://mempool.space/api/v1/mining/hashrate/3d", timeout=10
        ).json()
        hashrates = hr.get("hashrates", [])
        if hashrates:
            avg_hs = hashrates[-1].get("avgHashrate", 0)
            metrics["hash_rate_eh"] = round(avg_hs / 1e18, 2)
    except Exception:
        metrics["hash_rate_eh"] = 0.0

    # Mempool pending tx count from mempool.space
    try:
        mp = requests.get(
            "https://mempool.space/api/mempool", timeout=10
        ).json()
        metrics["mempool_size"] = mp.get("count", 0)
    except Exception:
        metrics["mempool_size"] = 0

    # 24h tx count + difficulty from blockchain.info
    try:
        stats = requests.get(
            "https://api.blockchain.info/stats", timeout=10
        ).json()
        metrics["tx_24h"]    = stats.get("n_tx", 0)
        metrics["difficulty"] = stats.get("difficulty", 0)
    except Exception:
        metrics.setdefault("tx_24h", 0)
        metrics.setdefault("difficulty", 0)

    return metrics


def get_macro_context() -> dict:
    """Return combined Fear & Greed + on-chain data for AI prompt injection."""
    return {
        "fear_greed": get_fear_greed(),
        "onchain":    get_onchain_btc(),
    }
