import json
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET

from .models import Watchlist, PortfolioEntry
from . import coingecko as cg


# ─── Auth ──────────────────────────────────────────────────────────────────────

def register(request):
    if request.method == 'POST':
        username = request.POST['username']
        email    = request.POST['email']
        password = request.POST['password']
        confirm  = request.POST['confirm_password']
        if password != confirm:
            messages.error(request, "Passwords do not match.")
            return redirect('register')
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken.")
            return redirect('register')
        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")
            return redirect('register')
        User.objects.create(username=username, email=email,
                            password=make_password(password))
        messages.success(request, "Account created! Please log in.")
        return redirect('login')
    return render(request, 'core/register.html')


def login_view(request):
    if request.method == 'POST':
        user = authenticate(request,
                            username=request.POST['username'],
                            password=request.POST['password'])
        if user:
            login(request, user)
            return redirect('home')
        messages.error(request, "Invalid username or password.")
        return redirect('login')
    return render(request, 'core/login.html')


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('login')


# ─── Live Price JSON API ────────────────────────────────────────────────────────

@require_GET
def api_prices(request):
    """
    GET /api/prices/?ids=bitcoin,ethereum,solana
    Returns live prices for requested coin IDs.
    Called by the frontend JS poller every 30 seconds.
    """
    ids_param = request.GET.get('ids', '')
    coin_ids  = [i.strip() for i in ids_param.split(',') if i.strip()]

    if not coin_ids:
        # Default: top 20 if no ids provided
        top = cg.get_top_coins(20)
        coin_ids = [c['id'] for c in top]

    prices = cg.get_prices_live(coin_ids)
    return JsonResponse({'prices': prices, 'timestamp': __import__('time').time()})


@require_GET
def api_ticker(request):
    """
    GET /api/ticker/
    Returns top 20 coins for the scrolling ticker bar.
    """
    coins = cg.get_top_coins(20)
    ticker = [
        {
            'id':     c['id'],
            'name':   c['name'],
            'symbol': c['symbol'].upper(),
            'price':  c['current_price'],
            'change': round(c.get('price_change_percentage_24h') or 0, 2),
            'image':  c.get('image', ''),
        }
        for c in coins
    ]
    return JsonResponse({'coins': ticker})


# ─── Pages ─────────────────────────────────────────────────────────────────────

def home(request):
    coins       = cg.get_top_coins(10)
    stats       = cg.get_global_stats()
    trending    = cg.get_trending()
    global_data = stats.get("data", {}) if stats else {}
    # Pass coin IDs to the template so JS knows which prices to poll
    coin_ids = [c['id'] for c in coins]
    return render(request, 'core/home.html', {
        'coins':       coins,
        'global_data': global_data,
        'trending':    trending,
        'coin_ids_json': json.dumps(coin_ids),
    })


def markets(request):
    query = request.GET.get('q', '').lower().strip()
    coins = cg.get_top_coins(100)
    if query:
        coins = [c for c in coins if query in c['name'].lower()
                 or query in c['symbol'].lower()]
    coin_ids = [c['id'] for c in coins]
    return render(request, 'core/markets.html', {
        'coins':         coins,
        'query':         query,
        'coin_ids_json': json.dumps(coin_ids),
    })


def live_prices(request):
    """Dedicated live prices dashboard page."""
    coins = cg.get_top_coins(50)
    coin_ids = [c['id'] for c in coins]
    return render(request, 'core/live_prices.html', {
        'coins':         coins,
        'coin_ids_json': json.dumps(coin_ids),
    })


def coin_detail(request, coin_id):
    coin = cg.get_coin_detail(coin_id)
    if not coin:
        messages.error(request, "Coin not found or API unavailable.")
        return redirect('markets')

    # 7-day price chart
    chart_7d  = cg.get_coin_chart(coin_id, 7)
    prices_7d, labels_7d = [], []
    if chart_7d and 'prices' in chart_7d:
        from datetime import datetime, timezone
        for ts, price in chart_7d['prices']:
            dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            labels_7d.append(dt.strftime('%b %d'))
            prices_7d.append(round(price, 6))

    # 30-day chart
    chart_30d = cg.get_coin_chart(coin_id, 30)
    prices_30d, labels_30d = [], []
    if chart_30d and 'prices' in chart_30d:
        from datetime import datetime, timezone
        for ts, price in chart_30d['prices']:
            dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            labels_30d.append(dt.strftime('%b %d'))
            prices_30d.append(round(price, 6))

    in_watchlist = False
    if request.user.is_authenticated:
        in_watchlist = Watchlist.objects.filter(
            user=request.user, coin_id=coin_id).exists()

    return render(request, 'core/coin_detail.html', {
        'coin':         coin,
        'prices_7d':    json.dumps(prices_7d),
        'labels_7d':    json.dumps(labels_7d),
        'prices_30d':   json.dumps(prices_30d),
        'labels_30d':   json.dumps(labels_30d),
        'in_watchlist': in_watchlist,
        'coin_id_json': json.dumps(coin_id),
    })


@login_required
def watchlist(request):
    items    = request.user.watchlist.all()
    coin_ids = [w.coin_id for w in items]
    live     = cg.get_prices_live(coin_ids) if coin_ids else {}
    return render(request, 'core/watchlist.html', {
        'items':         items,
        'live':          live,
        'coin_ids_json': json.dumps(coin_ids),
    })


@login_required
@require_POST
def watchlist_toggle(request):
    coin_id   = request.POST.get('coin_id')
    coin_name = request.POST.get('coin_name')
    coin_sym  = request.POST.get('coin_symbol', '').upper()
    obj, created = Watchlist.objects.get_or_create(
        user=request.user, coin_id=coin_id,
        defaults={'coin_name': coin_name, 'coin_symbol': coin_sym}
    )
    if not created:
        obj.delete()
        return JsonResponse({'status': 'removed'})
    return JsonResponse({'status': 'added'})


@login_required
def portfolio(request):
    entries  = request.user.portfolio.all()
    coin_ids = list({e.coin_id for e in entries})
    live     = cg.get_prices_live(coin_ids) if coin_ids else {}

    total_invested = sum(e.invested for e in entries)
    total_current  = sum(
        float(e.quantity) * live[e.coin_id]['price']
        for e in entries if e.coin_id in live
    )
    pnl = total_current - total_invested

    return render(request, 'core/portfolio.html', {
        'entries':        entries,
        'live':           live,
        'total_invested': total_invested,
        'total_current':  total_current,
        'pnl':            pnl,
        'coin_ids_json':  json.dumps(coin_ids),
    })


@login_required
@require_POST
def portfolio_add(request):
    coin_id   = request.POST.get('coin_id')
    coin_name = request.POST.get('coin_name')
    coin_sym  = request.POST.get('coin_symbol', '').upper()
    try:
        qty   = Decimal(request.POST.get('quantity', '0'))
        price = Decimal(request.POST.get('buy_price', '0'))
    except Exception:
        messages.error(request, "Invalid quantity or price.")
        return redirect('portfolio')
    if qty <= 0 or price <= 0:
        messages.error(request, "Quantity and price must be positive.")
        return redirect('portfolio')
    PortfolioEntry.objects.create(
        user=request.user, coin_id=coin_id,
        coin_name=coin_name, coin_symbol=coin_sym,
        quantity=qty, buy_price=price
    )
    messages.success(request, f"Added {qty} {coin_sym} to your portfolio.")
    return redirect('portfolio')


@login_required
@require_POST
def portfolio_delete(request, pk):
    entry = get_object_or_404(PortfolioEntry, pk=pk, user=request.user)
    entry.delete()
    messages.success(request, "Entry removed.")
    return redirect('portfolio')


# ─── News ───────────────────────────────────────────────────────────────────────

def news(request):
    import xml.etree.ElementTree as ET
    import urllib.request
    articles = []
    try:
        req = urllib.request.Request(
            "https://www.coindesk.com/arc/outboundfeeds/rss/",
            headers={"User-Agent": "EyeOnCrypto/2.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as r:
            tree = ET.parse(r)
        ns = {'media': 'http://search.yahoo.com/mrss/'}
        for item in tree.findall('.//item')[:20]:
            thumb = None
            media = item.find('media:thumbnail', ns)
            if media is not None:
                thumb = media.get('url')
            articles.append({
                'title':       (item.findtext('title') or '').strip(),
                'link':        (item.findtext('link') or '').strip(),
                'description': (item.findtext('description') or '').strip()[:180] + '…',
                'pubDate':     (item.findtext('pubDate') or '').strip(),
                'thumbnail':   thumb,
            })
    except Exception:
        articles = []
    return render(request, 'core/news.html', {'articles': articles})


# ─── API Status page ───────────────────────────────────────────────────────────

def api_status(request):
    """Shows which APIs are reachable — useful for debugging."""
    import urllib.request, time
    results = []

    tests = [
        ("CoinGecko Markets",   "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=1&page=1"),
        ("CoinGecko Global",    "https://api.coingecko.com/api/v3/global"),
        ("Binance Ticker",      "https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT"),
    ]

    for name, url in tests:
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "EyeOnCrypto/2.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                r.read()
            ms = int((time.time() - t0) * 1000)
            results.append({"name": name, "status": "ok", "ms": ms})
        except Exception as e:
            ms = int((time.time() - t0) * 1000)
            results.append({"name": name, "status": "error", "ms": ms, "error": str(e)})

    return render(request, 'core/api_status.html', {'results': results})
