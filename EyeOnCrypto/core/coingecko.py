"""
CoinGecko + Binance dual-source API module.

Strategy:
  - Page loads: Django fetches from CoinGecko server-side (cached 30s)
  - Live updates: Frontend JS calls Binance WebSocket / REST directly
  - If CoinGecko is down: returns mock data so the UI still renders

No API key required for either service.
"""

import json
import time
import threading
import urllib.request
import urllib.error

CG_BASE  = "https://api.coingecko.com/api/v3"
HEADERS  = {"User-Agent": "Mozilla/5.0 EyeOnCrypto/2.0", "Accept": "application/json"}

# ── Thread-safe cache ─────────────────────────────────────────────────────────
_cache = {}
_lock  = threading.Lock()

def _get_cache(key):
    with _lock:
        e = _cache.get(key)
        if e and time.time() < e["exp"]:
            return e["data"]
    return None

def _set_cache(key, data, ttl=30):
    with _lock:
        _cache[key] = {"data": data, "exp": time.time() + ttl}

def _stale(key):
    """Return stale cached data regardless of expiry."""
    with _lock:
        e = _cache.get(key)
        return e["data"] if e else None

# ── HTTP fetch with stale fallback ────────────────────────────────────────────
def _fetch(path, ttl=30):
    key = path
    hit = _get_cache(key)
    if hit is not None:
        return hit

    url = CG_BASE + path
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())
        _set_cache(key, data, ttl)
        return data
    except urllib.error.HTTPError as e:
        return _stale(key)  # return stale on 429 / 5xx
    except Exception:
        return _stale(key)

# ── Mock data (shown when API is completely unavailable) ──────────────────────
MOCK_COINS = [
    {"id":"bitcoin","symbol":"btc","name":"Bitcoin","image":"https://assets.coingecko.com/coins/images/1/large/bitcoin.png","current_price":67420,"market_cap":1327000000000,"market_cap_rank":1,"total_volume":28000000000,"price_change_percentage_24h":1.23,"price_change_percentage_1h_in_currency":0.12,"price_change_percentage_7d_in_currency":3.45},
    {"id":"ethereum","symbol":"eth","name":"Ethereum","image":"https://assets.coingecko.com/coins/images/279/large/ethereum.png","current_price":3521,"market_cap":423000000000,"market_cap_rank":2,"total_volume":14000000000,"price_change_percentage_24h":-0.87,"price_change_percentage_1h_in_currency":-0.05,"price_change_percentage_7d_in_currency":2.11},
    {"id":"tether","symbol":"usdt","name":"Tether","image":"https://assets.coingecko.com/coins/images/325/large/Tether.png","current_price":1.00,"market_cap":112000000000,"market_cap_rank":3,"total_volume":52000000000,"price_change_percentage_24h":0.01,"price_change_percentage_1h_in_currency":0.00,"price_change_percentage_7d_in_currency":0.02},
    {"id":"binancecoin","symbol":"bnb","name":"BNB","image":"https://assets.coingecko.com/coins/images/825/large/bnb-icon2_2x.png","current_price":598,"market_cap":87000000000,"market_cap_rank":4,"total_volume":1800000000,"price_change_percentage_24h":0.54,"price_change_percentage_1h_in_currency":0.08,"price_change_percentage_7d_in_currency":-1.20},
    {"id":"solana","symbol":"sol","name":"Solana","image":"https://assets.coingecko.com/coins/images/4128/large/solana.png","current_price":172,"market_cap":81000000000,"market_cap_rank":5,"total_volume":3200000000,"price_change_percentage_24h":2.34,"price_change_percentage_1h_in_currency":0.31,"price_change_percentage_7d_in_currency":7.89},
    {"id":"ripple","symbol":"xrp","name":"XRP","image":"https://assets.coingecko.com/coins/images/44/large/xrp-symbol-white-128.png","current_price":0.5812,"market_cap":32000000000,"market_cap_rank":6,"total_volume":1400000000,"price_change_percentage_24h":-1.10,"price_change_percentage_1h_in_currency":-0.22,"price_change_percentage_7d_in_currency":0.44},
    {"id":"usd-coin","symbol":"usdc","name":"USDC","image":"https://assets.coingecko.com/coins/images/6319/large/usdc.png","current_price":1.00,"market_cap":28000000000,"market_cap_rank":7,"total_volume":7800000000,"price_change_percentage_24h":0.00,"price_change_percentage_1h_in_currency":0.01,"price_change_percentage_7d_in_currency":0.01},
    {"id":"staked-ether","symbol":"steth","name":"Lido Staked Ether","image":"https://assets.coingecko.com/coins/images/13442/large/steth_logo.png","current_price":3518,"market_cap":27000000000,"market_cap_rank":8,"total_volume":98000000,"price_change_percentage_24h":-0.91,"price_change_percentage_1h_in_currency":-0.04,"price_change_percentage_7d_in_currency":2.08},
    {"id":"cardano","symbol":"ada","name":"Cardano","image":"https://assets.coingecko.com/coins/images/975/large/cardano.png","current_price":0.4521,"market_cap":16000000000,"market_cap_rank":9,"total_volume":420000000,"price_change_percentage_24h":0.76,"price_change_percentage_1h_in_currency":0.05,"price_change_percentage_7d_in_currency":1.33},
    {"id":"dogecoin","symbol":"doge","name":"Dogecoin","image":"https://assets.coingecko.com/coins/images/5/large/dogecoin.png","current_price":0.1612,"market_cap":23000000000,"market_cap_rank":10,"total_volume":1100000000,"price_change_percentage_24h":3.21,"price_change_percentage_1h_in_currency":0.44,"price_change_percentage_7d_in_currency":12.4},
]

# ── Public API ────────────────────────────────────────────────────────────────

def get_top_coins(per_page=100):
    path = (f"/coins/markets?vs_currency=usd&order=market_cap_desc"
            f"&per_page={per_page}&page=1&sparkline=false"
            f"&price_change_percentage=1h,24h,7d")
    data = _fetch(path, ttl=30)
    if data:
        return data
    # Return mock data so the UI always renders something
    return MOCK_COINS[:per_page]


def get_prices_live(coin_ids: list):
    if not coin_ids:
        return {}
    ids  = ",".join(coin_ids[:50])
    path = (f"/simple/price?ids={ids}&vs_currencies=usd"
            f"&include_24hr_change=true&include_1hr_change=true"
            f"&include_market_cap=true&include_24hr_vol=true")
    data = _fetch(path, ttl=20)
    if data:
        result = {}
        for cid, vals in data.items():
            result[cid] = {
                "price":      vals.get("usd", 0),
                "change_24h": round(vals.get("usd_24h_change") or 0, 4),
                "change_1h":  round(vals.get("usd_1h_change") or 0, 4),
                "market_cap": vals.get("usd_market_cap", 0),
                "volume_24h": vals.get("usd_24h_vol", 0),
            }
        return result
    # Fallback: return mock prices for requested IDs
    mock_map = {c["id"]: {"price": c["current_price"],
                           "change_24h": c["price_change_percentage_24h"],
                           "change_1h":  c["price_change_percentage_1h_in_currency"],
                           "market_cap": c["market_cap"],
                           "volume_24h": c["total_volume"]}
                for c in MOCK_COINS}
    return {cid: mock_map[cid] for cid in coin_ids if cid in mock_map}


def get_coin_detail(coin_id):
    path = (f"/coins/{coin_id}?localization=false&tickers=false"
            f"&market_data=true&community_data=false&developer_data=false")
    return _fetch(path, ttl=60)


def get_coin_chart(coin_id, days=7):
    path = f"/coins/{coin_id}/market_chart?vs_currency=usd&days={days}"
    return _fetch(path, ttl=300)


def get_global_stats():
    return _fetch("/global", ttl=120)


def get_trending():
    data = _fetch("/search/trending", ttl=300)
    if data:
        return data.get("coins", [])[:6]
    return []
