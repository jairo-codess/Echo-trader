import streamlit as st
import pandas as pd
import ccxt
from streamlit_autorefresh import st_autorefresh
from datetime import datetime, timezone

st.set_page_config(page_title="ECHO TRADER", page_icon="📈", layout="centered")
st.title("ECHO TRADER")
st.caption("Paper trading only • $50 simulated starting balance • No live orders")

# Refresh the dashboard while the page is open.
st_autorefresh(interval=60_000, key="echo_refresh")

STARTING_CASH = 50.0
MAX_POSITION_FRACTION = 0.25
STOP_LOSS = 0.015
TAKE_PROFIT = 0.025
DAILY_LOSS_LIMIT = 0.03
MAX_DRAWDOWN = 0.10
FEE_RATE = 0.001
SLIPPAGE = 0.0005

if "cash" not in st.session_state:
    st.session_state.cash = STARTING_CASH
    st.session_state.position = None
    st.session_state.trades = []
    st.session_state.equity_peak = STARTING_CASH
    st.session_state.day_start_equity = STARTING_CASH
    st.session_state.day = datetime.now(timezone.utc).date()

def fetch_data(symbol):
    exchange = ccxt.binance({"enableRateLimit": True})
    candles = exchange.fetch_ohlcv(symbol, timeframe="15m", limit=100)
    df = pd.DataFrame(candles, columns=["time", "open", "high", "low", "close", "volume"])
    df["ema9"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()
    delta = df["close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, pd.NA)
    df["rsi"] = 100 - (100 / (1 + rs))
    return df

def equity(mark_price):
    pos = st.session_state.position
    unrealized = 0.0 if pos is None else pos["qty"] * (mark_price - pos["entry"])
    return st.session_state.cash + (0 if pos is None else pos["qty"] * mark_price) + unrealized

st.info("This is a simple rules-based demo strategy, not an AI prediction system. It uses 15-minute EMA 9/21 and RSI signals. It does not place real trades.")
symbol = st.selectbox("Market", ["BTC/USDT", "ETH/USDT"])
try:
    df = fetch_data(symbol)
    last = df.iloc[-1]
    price = float(last["close"])
    st.metric(f"{symbol} last price", f"${price:,.2f}")
    st.caption(f"Updated candle: {datetime.fromtimestamp(last['time']/1000, timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    fast_up = last["ema9"] > last["ema21"]
    rsi = float(last["rsi"]) if pd.notna(last["rsi"]) else 50.0
    signal = "BUY" if fast_up and 45 <= rsi <= 68 else ("SELL / EXIT" if (not fast_up or rsi >= 75) else "WAIT")
    st.subheader("Current strategy signal")
    st.write(f"**{signal}**  •  RSI: {rsi:.1f}")

    pos = st.session_state.position
    current_equity = equity(price)
    st.session_state.equity_peak = max(st.session_state.equity_peak, current_equity)
    drawdown = (st.session_state.equity_peak - current_equity) / st.session_state.equity_peak
    daily_loss = max(0, (st.session_state.day_start_equity - current_equity) / st.session_state.day_start_equity)
    halted = drawdown >= MAX_DRAWDOWN or daily_loss >= DAILY_LOSS_LIMIT

    # Simulated exit rules
    if pos:
        change = (price - pos["entry"]) / pos["entry"]
        if change <= -STOP_LOSS or change >= TAKE_PROFIT or signal == "SELL / EXIT":
            exit_price = price * (1 - SLIPPAGE)
            proceeds = pos["qty"] * exit_price * (1 - FEE_RATE)
            pnl = proceeds - pos["cost"]
            st.session_state.cash += proceeds
            st.session_state.trades.append({
                "time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "side": "SELL", "price": exit_price, "pnl": pnl
            })
            st.session_state.position = None
            st.success(f"Simulated position closed. P/L: ${pnl:.2f}")
            pos = None

    # Simulated entry; no leverage, max 25% of current cash.
    if pos is None and signal == "BUY" and not halted:
        spend = min(st.session_state.cash, current_equity * MAX_POSITION_FRACTION)
        if spend > 1:
            entry_price = price * (1 + SLIPPAGE)
            qty = (spend * (1 - FEE_RATE)) / entry_price
            cost = spend
            st.session_state.cash -= cost
            st.session_state.position = {"entry": entry_price, "qty": qty, "cost": cost}
            st.session_state.trades.append({
                "time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "side": "BUY", "price": entry_price, "pnl": 0.0
            })
            st.success(f"Simulated BUY opened using ${spend:.2f}.")

    pos = st.session_state.position
    current_equity = equity(price)
    c1, c2 = st.columns(2)
    c1.metric("Simulated cash", f"${st.session_state.cash:.2f}")
    c2.metric("Estimated equity", f"${current_equity:.2f}")
    st.write("**Open position:**", "None" if pos is None else f"{pos['qty']:.6f} {symbol.split('/')[0]} at ${pos['entry']:,.2f}")
    if halted:
        st.warning("Risk brake active: daily loss or maximum drawdown limit reached. New simulated entries are paused.")
    st.line_chart(df.set_index(pd.to_datetime(df["time"], unit="ms", utc=True))["close"])
except Exception as exc:
    st.error("Could not load market data right now. Check your connection and refresh.")
    st.caption(f"Technical detail: {exc}")

st.subheader("Recent simulated trades")
if st.session_state.trades:
    st.dataframe(pd.DataFrame(st.session_state.trades).tail(20), use_container_width=True)
else:
    st.write("No simulated trades yet.")

st.divider()
if st.button("Reset paper account to $50"):
    for key in ["cash", "position", "trades", "equity_peak", "day_start_equity", "day"]:
        st.session_state.pop(key, None)
    st.rerun()

st.caption("Educational paper-trading prototype. It may make losing simulated trades. It is not financial advice and is not connected to a broker.")
