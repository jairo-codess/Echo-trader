# ECHO TRADER 2

A phone-friendly Streamlit **paper-trading** dashboard using Kraken public market data.

## Current features
- BTC/USD and ETH/USD market scanner with live ticker prices and 15-minute candle indicators.
- EMA 9/21 and RSI rules-based signals with an explanation.
- Start/Stop controls; the bot starts stopped.
- Simulated entries and exits with fee and slippage assumptions.
- Protective stop-loss and take-profit checks on each app refresh.
- Daily-loss and maximum-drawdown brakes.
- Paper portfolio, realized P/L, win rate, trade journal, and CSV export.
- Historical strategy backtest using prior-candle signals and next-candle open execution.
- Supabase-backed state persistence using the existing `bot_state` table.

## Supabase setup
Add `SUPABASE_URL` and `SUPABASE_KEY` to Streamlit secrets. The existing table must support an `id` text key and a `state` JSON/JSONB column. Without these secrets, the app will still run, but saved account state will not survive a full app restart.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Important boundaries
This is not an AI prediction system. Signals are deterministic EMA/RSI rules. No broker is connected, and no real orders, leverage, or live-money execution are implemented. The app only updates while its Streamlit session is active; a 15-second UI refresh is not a 24/7 background trading service. Backtests and paper results do not predict future performance.
