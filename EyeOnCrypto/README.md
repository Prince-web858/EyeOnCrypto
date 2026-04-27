# EyeOnCrypto 🔍

A full-featured Django cryptocurrency tracking app with real-time live prices.

## Quick Start

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000

## How Live Prices Work

| Layer | Source | Method | Refresh |
|-------|--------|--------|---------|
| Page load | CoinGecko API | Server-side (Django) | 30s cache |
| Live price updates | **Binance API** | Browser-direct (JS) | Every 15s |
| Fallback | CoinGecko API | Browser → Django → CoinGecko | Every 15s |

**No API key required for either service.**

The browser calls `https://api.binance.com` directly — no server round-trip needed
for live updates. Prices flash green/red when they change.

## Troubleshooting API Issues

Visit **http://127.0.0.1:8000/api/status/** to see which APIs are reachable.

- **Page loads show old/mock data** → CoinGecko blocked on your server.
  Allow outbound HTTPS to `api.coingecko.com` in your firewall.
- **Live prices not updating** → Check browser console for CORS/network errors.
  Binance public API should work from any browser without a key.
- **Rate limited (429)** → The app caches aggressively to avoid this.
  Wait 1 minute and reload.

## Pages

| URL | Description |
|-----|-------------|
| `/` | Dashboard: global stats, trending, top 10 |
| `/markets/` | Top 100 coins table with live prices |
| `/live/` | Live price cards with 15s auto-refresh |
| `/coin/<id>/` | Coin detail: chart, stats, add to watchlist/portfolio |
| `/watchlist/` | Saved coins with live prices |
| `/portfolio/` | Holdings tracker with live P&L |
| `/news/` | CoinDesk RSS headlines |
| `/api/status/` | Check API connectivity |
| `/api/prices/` | JSON: live prices (server-side) |
| `/api/ticker/` | JSON: ticker bar data |

## APIs Used

- **CoinGecko** (https://www.coingecko.com/en/api) — free, no key needed
- **Binance** (https://binance-docs.github.io/apidocs/spot/en/) — free public endpoints, no key needed
