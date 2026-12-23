"""Crypto PAPER trading bot (virtual USDT only, no real orders, no API key).
Run: python paper_trading_bot.py    Stop: Ctrl+C
"""
import csv, json, os, time, urllib.request
import ccxt
from datetime import datetime, timezone

SYMBOL = "BTCUSDT"
START_USDT = 1000.0
TRADE_FRACTION = 0.20      # share of cash used per buy
FAST, SLOW = 9, 21         # moving averages on 1-minute candles
STOP_LOSS = 0.01           # 1%
TAKE_PROFIT = 0.02         # 2%
DAILY_LOSS_LIMIT = 0.03    # no new buys after a 3% drop in a day (UTC)
FEE = 0.001                # 0.1% per side
TDS = 0.01                 # 1% of sale value, credited against tax
TAX = 0.312                # 30% + 4% cess on winning trades; losses not set off
STATE, LOG = "paper_state.json", "paper_trades.csv"

# CCXT provides a unified interface to public exchange market-data APIs.
# Binance public market data is used here; no API key or trading permission is configured.
exchange = ccxt.binance({"enableRateLimit": True})
MARKET_SYMBOL = "BTC/USDT"

def closes():
    """Return recent 1-minute closes; use Binance REST directly if CCXT fails."""
    try:
        candles = exchange.fetch_ohlcv(
            MARKET_SYMBOL,
            timeframe="1m",
            limit=SLOW + 2
        )
        if len(candles) < SLOW + 1:
            raise ValueError(f"Not enough candles returned by CCXT: {len(candles)}")
        return [float(candle[4]) for candle in candles]
    except Exception as e:
        print("CCXT market-data request failed; trying Binance REST fallback:", e)
        url = f"https://data-api.binance.vision/api/v3/klines?symbol={SYMBOL}&interval=1m&limit={SLOW + 2}"
        with urllib.request.urlopen(url, timeout=10) as r:
            candles = json.load(r)
        if len(candles) < SLOW + 1:
            raise ValueError(f"Not enough candles returned by Binance REST: {len(candles)}")
        return [float(k[4]) for k in candles]

def load():
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    return {"cash": START_USDT, "qty": 0.0, "cost": 0.0, "entry": 0.0,
            "tax": 0.0, "tds": 0.0, "day": "", "day_equity": START_USDT}

def log(side, price, qty, pnl):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_utc", "side", "price", "qty", "pnl_usdt"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), side, price, qty, round(pnl, 4)])

def step(s, data):
    price, done = data[-1], data[:-1]   # signals use closed candles only
    avg = lambda d, n: sum(d[-n:]) / n
    up = avg(done, FAST) > avg(done, SLOW)
    crossed_up = up and avg(done[:-1], FAST) <= avg(done[:-1], SLOW)
    equity = s["cash"] + s["qty"] * price
    today = datetime.now(timezone.utc).date().isoformat()
    if s["day"] != today:
        s["day"], s["day_equity"] = today, equity

    if s["qty"]:
        change = price / s["entry"] - 1
        if change <= -STOP_LOSS or change >= TAKE_PROFIT or not up:
            value = s["qty"] * price
            proceeds = value * (1 - FEE)
            pnl = proceeds - s["cost"]
            s["cash"] += proceeds
            s["tds"] += value * TDS
            s["tax"] += max(value - s["qty"] * s["entry"], 0) * TAX  # fees not deductible
            log("SELL", price, s["qty"], pnl)
            s["qty"] = s["cost"] = s["entry"] = 0.0
    elif crossed_up and equity > s["day_equity"] * (1 - DAILY_LOSS_LIMIT):
        spend = s["cash"] * TRADE_FRACTION
        s["qty"] = spend * (1 - FEE) / price
        s["cost"], s["entry"] = spend, price
        s["cash"] -= spend
        log("BUY", price, s["qty"], 0)

    equity = s["cash"] + s["qty"] * price
    LIVE.update(symbol=SYMBOL, price=price, equity=equity, pl=equity - START_USDT,
                tax=s["tax"], tds=s["tds"], after_tax=equity - START_USDT - s["tax"],
                holding=bool(s["qty"]), time=f"{datetime.now():%H:%M:%S}", stamp=time.time())
    LIVE["history"] = (LIVE["history"] + [round(equity, 4)])[-1000:]
    print(f"{datetime.now():%H:%M:%S} {SYMBOL} {price:.2f} | value {equity:.2f} USDT "
          f"| P/L {equity - START_USDT:+.2f} | after tax {equity - START_USDT - s['tax']:+.2f} "
          f"| TDS held {s['tds']:.2f}")

import threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LIVE = {"history": []}

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Paper Trading Desk</title>
<style>
:root{--bg:#eef2f1;--card:#fff;--ink:#132a2e;--mute:#5d7376;--line:#cfdbd9;--up:#087f5b;--down:#c0392b}
@media(prefers-color-scheme:dark){:root{--bg:#0f2226;--card:#163036;--ink:#e6f1ef;--mute:#9bb3b4;--line:#2b4a50;--up:#4cd4a4;--down:#ff8a78}}
body{margin:0 auto;max-width:900px;padding:20px;background:var(--bg);color:var(--ink);font:15px "Segoe UI",system-ui,sans-serif}
h1{font-size:18px;margin:0}p{color:var(--mute);margin:4px 0}
#net{font-size:clamp(40px,11vw,76px);font-weight:700;margin:12px 0 0;font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;border-block:1px solid var(--line);padding:14px 0}
dt{color:var(--mute);font-size:13px}dd{margin:2px 0;font-size:20px}
canvas{width:100%;height:200px;background:var(--card);border-radius:6px}
.wrap{overflow-x:auto}table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
</style>
<h1>Paper Trading Desk</h1><p id="status">Connecting…</p>
<div id="net">0.00</div><p>Estimated profit or loss after tax (USDT, virtual money)</p>
<dl id="stats"></dl><p>Account value, this session</p><canvas id="chart" width="860" height="200"></canvas>
<h1 style="margin-top:20px">Trade log</h1><div class="wrap"><table><thead><tr><th>Time (UTC)<th>Side<th>Price<th>Quantity<th>P/L</tr></thead><tbody id="log"></tbody></table></div>
<script>
const $=id=>document.getElementById(id), f=n=>Number(n).toFixed(2), sign=n=>(n>=0?'+':'')+f(n), cls=n=>n>0?'up':n<0?'down':'';
async function tick(){try{
 const d=await (await fetch('/data')).json();
 if(!d.price){$('status').textContent='Waiting for price data. Check the terminal for errors.';return}
 $('status').textContent=d.symbol+', last update '+d.time+(Date.now()/1000-d.stamp>30?' (data is old)':'');
 $('net').textContent=sign(d.after_tax);$('net').className=cls(d.after_tax);
 $('stats').innerHTML=[['BTC price',f(d.price)],['Account value',f(d.equity)],['Profit/loss before tax',sign(d.pl)],['Estimated tax',f(d.tax)],['TDS held',f(d.tds)],['Position',d.holding?'Holding':'In cash']].map(x=>`<div><dt>${x[0]}</dt><dd>${x[1]}</dd></div>`).join('');
 $('log').innerHTML=d.trades.map(t=>`<tr><td>${t.time_utc.slice(0,19).replace('T',' ')}<td>${t.side}<td>${f(t.price)}<td>${Number(t.qty).toFixed(6)}<td class="${cls(+t.pnl_usdt)}">${t.side=='SELL'?sign(t.pnl_usdt):''}</tr>`).join('')||'<tr><td colspan="5">No trades yet. The bot buys when the averages cross.</tr>';
 const c=$('chart'),x=c.getContext('2d'),h=d.history;x.clearRect(0,0,860,200);
 if(h.length>1){const lo=Math.min(...h),r=Math.max(...h)-lo||1;x.beginPath();h.forEach((v,i)=>x[i?'lineTo':'moveTo'](i*860/(h.length-1),185-(v-lo)/r*170));x.strokeStyle=getComputedStyle(document.body).color;x.lineWidth=2;x.stroke()}
}catch(e){$('status').textContent='Bot stopped. Run it again to continue.'}}
tick();setInterval(tick,3000);
</script></html>"""

def trades():
    if not os.path.exists(LOG):
        return []
    with open(LOG, newline="") as f:
        return list(csv.DictReader(f))[-50:][::-1]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/data":
            body, kind = json.dumps({**LIVE, "trades": trades()}), "application/json"
        else:
            body, kind = PAGE, "text/html"
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass

def serve():
    port = os.environ.get("PORT")   # set by hosts such as Render
    server = ThreadingHTTPServer(("0.0.0.0" if port else "127.0.0.1", int(port or 8000)), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if not port:
        print("Dashboard: http://127.0.0.1:8000")
        webbrowser.open("http://127.0.0.1:8000")

def main():
    state = load()
    serve()
    print("PAPER TRADING - no real money. Ctrl+C to stop.")
    while True:
        try:
            step(state, closes())
            with open(STATE, "w") as f:
                json.dump(state, f)
        except (OSError, ValueError) as e:
            print("Network/data error, retrying:", e)
        time.sleep(10)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
