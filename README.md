# PAPER-TRADING-BOT

BTC/USDT paper-trading simulator. It reads public Binance market data through the open-source CCXT library, with a direct Binance REST fallback, and records virtual trades only.

## Safety
- No exchange API key is used; only public market-data endpoints are called.
- Market data uses CCXT (https://github.com/ccxt/ccxt), with Binance REST fallback if CCXT fails.
- No real orders are placed.
- Starting virtual balance: 1,000 USDT.
- This is an experimental simulator, not investment or tax advice.

## Run locally
```bash
python paper_trading_bot.py
```
Open http://127.0.0.1:8000 and stop with Ctrl+C.

## Render deployment
Create a new **Python Web Service** connected to this repository.

- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `python paper_trading_bot.py`
- Region: Singapore (recommended for users in India)
- Plan: Free
- Auto-deploy: Off (manual deploy)

The app binds to Render's `PORT` environment variable.

## Important storage note
The bot writes `paper_state.json` and `paper_trades.csv` in its working directory. Render's default filesystem is ephemeral, so those files may be lost on restart or redeploy. Configure a persistent disk or external database before relying on long-term trade history.

## Strategy settings
Edit the constants near the top of `paper_trading_bot.py` to adjust the symbol, virtual balance, trade fraction, moving-average lengths, stop loss, take profit, daily loss threshold, fees, and tax assumptions.
