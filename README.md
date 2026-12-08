# ECHO TRADER v1

A phone-friendly Streamlit paper-trading prototype.

## What it does
- Watches BTC/USDT or ETH/USDT public market candles from Binance.
- Uses a simple 15-minute EMA 9/21 and RSI ruleset.
- Starts with a $50 simulated balance.
- Simulates entries/exits, fees, slippage, stop loss, take profit, and risk brakes.
- Does **not** connect to a broker or place real orders.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy
Push `app.py` and `requirements.txt` to a GitHub repository, then deploy that repository with Streamlit Community Cloud. Select `app.py` as the main file.

## Important limitations
This is a rules-based demo, not an AI trading system. It only refreshes while the app session is active; free hosting may sleep, and session state may reset. Paper results are not evidence of future profitability. Do not add exchange API keys or real-money execution to this prototype.
