/* ═══════════════════════════════════════════════════════════════════
   EyeOnCrypto — Live Price Engine
   Primary:  Binance REST API (browser-direct, no key, no CORS issues)
   Fallback: /api/prices/ (Django → CoinGecko server-side)
   Refresh:  every 15 seconds
   ═══════════════════════════════════════════════════════════════════ */

// ── CoinGecko ID → Binance symbol map ────────────────────────────
const CG_TO_BINANCE = {
  "bitcoin":       "BTCUSDT",
  "ethereum":      "ETHUSDT",
  "tether":        null,           // stablecoin — skip
  "binancecoin":   "BNBUSDT",
  "solana":        "SOLUSDT",
  "ripple":        "XRPUSDT",
  "usd-coin":      null,
  "staked-ether":  "STETHUSDT",
  "cardano":       "ADAUSDT",
  "dogecoin":      "DOGEUSDT",
  "tron":          "TRXUSDT",
  "avalanche-2":   "AVAXUSDT",
  "shiba-inu":     "SHIBUSDT",
  "polkadot":      "DOTUSDT",
  "chainlink":     "LINKUSDT",
  "bitcoin-cash":  "BCHUSDT",
  "near":          "NEARUSDT",
  "matic-network": "MATICUSDT",
  "litecoin":      "LTCUSDT",
  "uniswap":       "UNIUSDT",
  "stellar":       "XLMUSDT",
  "monero":        "XMRUSDT",
  "ethereum-classic": "ETCUSDT",
  "cosmos":        "ATOMUSDT",
  "internet-computer": "ICPUSDT",
  "filecoin":      "FILUSDT",
  "aave":          "AAVEUSDT",
  "hedera-hashgraph": "HBARUSDT",
  "vechain":       "VETUSDT",
  "aptos":         "APTUSDT",
  "arbitrum":      "ARBUSDT",
  "optimism":      "OPUSDT",
  "injective-protocol": "INJUSDT",
  "sui":           "SUIUSDT",
  "render-token":  "RENDERUSDT",
  "fetch-ai":      "FETUSDT",
  "the-graph":     "GRTUSDT",
  "fantom":        "FTMUSDT",
  "sandbox":       "SANDUSDT",
  "decentraland":  "MANASUDT",
};

const BINANCE_REST = "https://api.binance.com/api/v3";
const DJANGO_API   = "/api/prices/";
const REFRESH_MS   = 15000;  // 15 seconds

// ── State ─────────────────────────────────────────────────────────
let lastPrices  = {};
let coinIds     = [];
let refreshTimer = null;

// ── DOM helpers ───────────────────────────────────────────────────
function setStatus(text, color) {
  document.querySelectorAll('#live-status').forEach(el => {
    el.textContent = text;
    el.style.color = color;
  });
}

function fmtPrice(p) {
  if (p === null || p === undefined) return '—';
  if (p >= 1000)  return '$' + p.toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2});
  if (p >= 1)     return '$' + p.toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:4});
  if (p >= 0.01)  return '$' + p.toFixed(4);
  return '$' + p.toFixed(8);
}

function fmtChange(c) {
  if (c === null || c === undefined) return '—';
  const sign = c >= 0 ? '+' : '';
  return sign + c.toFixed(2) + '%';
}

// ── Apply price update to DOM ─────────────────────────────────────
function applyPrices(prices) {
  for (const [coinId, vals] of Object.entries(prices)) {
    const prev = lastPrices[coinId];

    // Price cells
    document.querySelectorAll(`[data-price-id="${coinId}"]`).forEach(el => {
      el.textContent = fmtPrice(vals.price);
      if (prev?.price != null) {
        const dir = vals.price > prev.price ? 'flash-up'
                  : vals.price < prev.price ? 'flash-down' : null;
        if (dir) {
          el.classList.remove('flash-up', 'flash-down');
          void el.offsetWidth;
          el.classList.add(dir);
          setTimeout(() => el.classList.remove(dir), 800);
        }
      }
    });

    // 24h change
    document.querySelectorAll(`[data-change-id="${coinId}"]`).forEach(el => {
      el.textContent = fmtChange(vals.change_24h);
      el.className = el.className.replace(/\b(up|down|neutral)\b/g, '');
      el.classList.add(vals.change_24h > 0 ? 'up' : vals.change_24h < 0 ? 'down' : 'neutral');
    });

    // 1h change
    document.querySelectorAll(`[data-change1h-id="${coinId}"]`).forEach(el => {
      el.textContent = fmtChange(vals.change_1h);
      el.className = el.className.replace(/\b(up|down|neutral)\b/g, '');
      el.classList.add(vals.change_1h > 0 ? 'up' : vals.change_1h < 0 ? 'down' : 'neutral');
    });

    // Portfolio current value
    document.querySelectorAll(`[data-portval-id="${coinId}"]`).forEach(el => {
      const qty = parseFloat(el.dataset.qty || 0);
      el.textContent = '$' + (qty * vals.price).toLocaleString('en-US',
        {minimumFractionDigits:2, maximumFractionDigits:2});
    });

    // Portfolio P&L
    document.querySelectorAll(`[data-pnl-id="${coinId}"]`).forEach(el => {
      const qty      = parseFloat(el.dataset.qty || 0);
      const buyPrice = parseFloat(el.dataset.buyPrice || 0);
      const pnl      = qty * (vals.price - buyPrice);
      el.textContent = (pnl >= 0 ? '+' : '') + '$' + Math.abs(pnl).toLocaleString('en-US',
        {minimumFractionDigits:2, maximumFractionDigits:2});
      if (pnl < 0) el.textContent = '-$' + Math.abs(pnl).toLocaleString('en-US',
        {minimumFractionDigits:2, maximumFractionDigits:2});
      el.className = el.className.replace(/\b(up|down|neutral)\b/g, '');
      el.classList.add(pnl > 0 ? 'up' : pnl < 0 ? 'down' : 'neutral');
    });

    lastPrices[coinId] = vals;
  }

  refreshPortfolioTotals();
}

function refreshPortfolioTotals() {
  const investedEl = document.getElementById('total-invested');
  const currentEl  = document.getElementById('total-current');
  const pnlEl      = document.getElementById('pnl-total');
  if (!currentEl) return;

  let total = 0;
  document.querySelectorAll('[data-portval-id]').forEach(el => {
    total += parseFloat(el.textContent.replace(/[$,]/g, '') || 0);
  });

  currentEl.textContent = '$' + total.toLocaleString('en-US',
    {minimumFractionDigits:2, maximumFractionDigits:2});

  if (pnlEl && investedEl) {
    const invested = parseFloat(investedEl.dataset.value || 0);
    const pnl      = total - invested;
    const abs      = Math.abs(pnl).toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2});
    pnlEl.textContent = (pnl >= 0 ? '+$' : '-$') + abs;
    pnlEl.className   = pnlEl.className.replace(/\b(up|down|neutral)\b/g, '');
    pnlEl.classList.add(pnl > 0 ? 'up' : pnl < 0 ? 'down' : 'neutral');
  }
}

// ── Binance fetch (primary) ───────────────────────────────────────
async function fetchBinance(ids) {
  const symbols = ids.map(id => CG_TO_BINANCE[id]).filter(Boolean);
  if (!symbols.length) return null;

  // Binance 24hr ticker endpoint - returns price + 24h change
  const symbolsJson = JSON.stringify(symbols);
  const url = `${BINANCE_REST}/ticker/24hr?symbols=${encodeURIComponent(symbolsJson)}`;
  const res  = await fetch(url);
  if (!res.ok) throw new Error('Binance HTTP ' + res.status);
  const tickers = await res.json();

  // Build reverse map: BTCUSDT → bitcoin
  const reverse = {};
  for (const [cgId, sym] of Object.entries(CG_TO_BINANCE)) {
    if (sym) reverse[sym] = cgId;
  }

  const prices = {};
  for (const t of tickers) {
    const cgId = reverse[t.symbol];
    if (!cgId) continue;
    prices[cgId] = {
      price:      parseFloat(t.lastPrice),
      change_24h: parseFloat(t.priceChangePercent),
      change_1h:  lastPrices[cgId]?.change_1h ?? 0,  // Binance doesn't give 1h
    };
  }
  return prices;
}

// ── Django/CoinGecko fetch (fallback) ─────────────────────────────
async function fetchDjango(ids) {
  const url = `${DJANGO_API}?ids=${ids.join(',')}`;
  const res  = await fetch(url);
  if (!res.ok) throw new Error('Django API HTTP ' + res.status);
  const data = await res.json();
  return data.prices || {};
}

// ── Main poll loop ────────────────────────────────────────────────
async function poll() {
  if (!coinIds.length) return;
  setStatus('⟳ Updating…', 'var(--accent)');

  let prices = null;
  let source  = '';

  try {
    prices = await fetchBinance(coinIds);
    source = 'Binance';
  } catch (e) {
    // Binance failed — try Django/CoinGecko
  }

  if (!prices || Object.keys(prices).length === 0) {
    try {
      prices = await fetchDjango(coinIds);
      source = 'CoinGecko';
    } catch (e) {
      setStatus('✕ API unavailable', 'var(--red)');
      return;
    }
  }

  if (prices && Object.keys(prices).length > 0) {
    applyPrices(prices);
    const t = new Date().toLocaleTimeString();
    setStatus(`● Live · ${t} · ${source}`, 'var(--green)');
  }
}

// ── Ticker bar ────────────────────────────────────────────────────
async function initTicker() {
  const bar = document.getElementById('ticker-inner');
  if (!bar) return;

  let coins = [];
  // Try Django ticker endpoint first (server-side cached CoinGecko)
  try {
    const res = await fetch('/api/ticker/');
    if (res.ok) {
      const data = await res.json();
      coins = data.coins || [];
    }
  } catch (e) {}

  if (!coins.length) return;

  let html = '';
  for (const c of coins) {
    const up  = c.change >= 0;
    const cls = up ? 'up' : 'down';
    const arr = up ? '▲' : '▼';
    html += `
      <a class="ticker-item" href="/coin/${c.id}/">
        <img src="${c.image}" alt="${c.symbol}" onerror="this.style.display='none'">
        <span class="ticker-sym">${c.symbol}</span>
        <span class="ticker-price">${fmtPrice(c.price)}</span>
        <span class="ticker-chg ${cls}">${arr} ${(c.change >= 0 ? '+' : '')}${c.change.toFixed(2)}%</span>
      </a>`;
  }
  bar.innerHTML = html + html;  // duplicate for seamless loop

  // After ticker loads, also update ticker prices from Binance every 15s
  startTickerLive(coins);
}

function startTickerLive(initialCoins) {
  const ids = initialCoins.map(c => c.id);
  setInterval(async () => {
    let prices = null;
    try { prices = await fetchBinance(ids); } catch(e) {}
    if (!prices) return;

    document.querySelectorAll('.ticker-item').forEach(el => {
      const href = el.getAttribute('href') || '';
      const coinId = href.replace('/coin/', '').replace('/', '');
      const vals = prices[coinId];
      if (!vals) return;
      const priceEl  = el.querySelector('.ticker-price');
      const changeEl = el.querySelector('.ticker-chg');
      if (priceEl)  priceEl.textContent  = fmtPrice(vals.price);
      if (changeEl) {
        changeEl.textContent = (vals.change_24h >= 0 ? '▲ +' : '▼ ') + vals.change_24h.toFixed(2) + '%';
        changeEl.className   = 'ticker-chg ' + (vals.change_24h >= 0 ? 'up' : 'down');
      }
    });
  }, REFRESH_MS);
}

// ── Watchlist AJAX toggle ─────────────────────────────────────────
function initWatchlistBtn() {
  const btn = document.getElementById('watchlist-btn');
  if (!btn) return;
  btn.addEventListener('click', async () => {
    const csrf = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';
    const form = new FormData();
    form.append('coin_id',     btn.dataset.coinId);
    form.append('coin_name',   btn.dataset.coinName);
    form.append('coin_symbol', btn.dataset.coinSymbol);
    form.append('csrfmiddlewaretoken', csrf);
    const res  = await fetch('/watchlist/toggle/', {method:'POST', body:form});
    const data = await res.json();
    if (data.status === 'added') {
      btn.textContent = '★ Remove from Watchlist';
      btn.classList.replace('btn-outline', 'btn-accent');
    } else {
      btn.textContent = '☆ Add to Watchlist';
      btn.classList.replace('btn-accent', 'btn-outline');
    }
  });
}

// ── Portfolio modal ───────────────────────────────────────────────
function initModal() {
  const open    = document.getElementById('open-portfolio-modal');
  const close   = document.getElementById('close-modal');
  const overlay = document.getElementById('portfolio-modal');
  if (!open || !overlay) return;
  open.addEventListener('click',  () => overlay.classList.add('open'));
  close.addEventListener('click', () => overlay.classList.remove('open'));
  overlay.addEventListener('click', e => { if (e.target === overlay) overlay.classList.remove('open'); });
}

// ── Market search ─────────────────────────────────────────────────
function initSearch() {
  const input = document.getElementById('market-search');
  if (!input) return;
  input.addEventListener('input', () => {
    const q = input.value.toLowerCase();
    document.querySelectorAll('.coin-row').forEach(row => {
      row.style.display = (row.dataset.name || '').includes(q) ? '' : 'none';
    });
  });
}

// ── Flash messages ────────────────────────────────────────────────
function initAlerts() {
  document.querySelectorAll('.close-btn').forEach(btn =>
    btn.addEventListener('click', () => btn.closest('.alert-msg').remove())
  );
  setTimeout(() => {
    document.querySelectorAll('.alert-msg').forEach(el => {
      el.style.transition = 'opacity 0.5s';
      el.style.opacity    = '0';
      setTimeout(() => el.remove(), 500);
    });
  }, 4000);
}

// ── Countdown ring (live page) ────────────────────────────────────
function initCountdownRing() {
  const ring = document.getElementById('countdown-ring');
  if (!ring) return;
  const total = REFRESH_MS / 1000;
  let elapsed = 0;
  setInterval(() => {
    elapsed = (elapsed + 1) % total;
    ring.style.strokeDashoffset = 75.4 - (elapsed / total) * 75.4;
  }, 1000);
}

// ── Boot ──────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initAlerts();
  initWatchlistBtn();
  initModal();
  initSearch();
  initCountdownRing();
  initTicker();

  // Start live price polling if page declares COIN_IDS
  if (typeof COIN_IDS !== 'undefined' && COIN_IDS.length > 0) {
    coinIds = COIN_IDS;
    poll();  // immediate first fetch
    refreshTimer = setInterval(poll, REFRESH_MS);
  }
});
