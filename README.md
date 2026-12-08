# ECHO TRADER v1

A phone-friendly Streamlit paper-trading prototype using Kraken public market data.

- Watches BTC/USD or ETH/USD 15-minute candles.
- Uses EMA 9/21 and RSI rules.
- Starts with $50 simulated cash.
- Simulates trades only; no broker connection, API keys, leverage, or live orders.

Deploy by pushing `app.py` and `requirements.txt` to GitHub, then selecting `app.py` in Streamlit Community Cloud.

This is a rules-based demo, not an AI prediction system. The dashboard only refreshes while its session is active. Paper results do not predict future performance.
