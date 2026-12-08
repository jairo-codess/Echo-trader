
import streamlit as st
import pandas as pd
import ccxt
from supabase import create_client
from streamlit_autorefresh import st_autorefresh
from datetime import datetime, timezone

st.set_page_config(page_title="ECHO TRADER", page_icon="📈", layout="centered")

st.title("ECHO TRADER")
st.caption("Paper trading only • $50 simulated starting balance • No live orders")

st_autorefresh(interval=5_000, key="echo_refresh")

STARTING_CASH = 50.0
MAX_POSITION_FRACTION = 0.25
STOP_LOSS = 0.015
TAKE_PROFIT = 0.025
DAILY_LOSS_LIMIT = 0.03
MAX_DRAWDOWN = 0.10
FEE_RATE = 0.001
SLIPPAGE = 0.0005

@st.cache_resource
def get_supabase():
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )


def load_saved_state():
    try:
        client = get_supabase()
        result = (
            client.table("bot_state")
            .select("state")
            .eq("id", "main")
            .maybe_single()
            .execute()
        )
        if result and result.data:
            return result.data["state"]
    except Exception as e:
        st.warning(f"Could not load saved account: {e}")
    return None


def save_state():
    try:
        client = get_supabase()
        state = {
            "cash": st.session_state.cash,
            "position": st.session_state.position,
            "trades": st.session_state.trades,
            "equity_peak": st.session_state.equity_peak,
            "day_start_equity": st.session_state.day_start_equity,
        }
        client.table("bot_state").upsert({
            "id": "main",
            "state": state
        }).execute()
    except Exception as e:
        st.warning(f"Could not save account: {e}")



if "cash" not in st.session_state:
    saved_state = load_saved_state()

    if saved_state:
        st.session_state.cash = float(
            saved_state.get("cash", STARTING_CASH)
        )
        st.session_state.position = saved_state.get("position")
        st.session_state.trades = saved_state.get("trades", [])
        st.session_state.equity_peak = float(
            saved_state.get("equity_peak", STARTING_CASH)
        )
        st.session_state.day_start_equity = float(
            saved_state.get("day_start_equity", STARTING_CASH)
        )
    else:
        st.session_state.cash = STARTING_CASH
        st.session_state.position = None
        st.session_state.trades = []
        st.session_state.equity_peak = STARTING_CASH
        st.session_state.day_start_equity = STARTING_CASH

    st.session_state.previous_live_price = None



@st.cache_data(ttl=15)
def fetch_data(symbol):
    exchange = ccxt.kraken({"enableRateLimit": True})
    candles = exchange.fetch_ohlcv(symbol, timeframe="15m", limit=100)

    df = pd.DataFrame(
        candles,
        columns=["time", "open", "high", "low", "close", "volume"]
    )

    df["ema9"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()

    delta = df["close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()

    rs = gain / loss.replace(0, pd.NA)
    df["rsi"] = 100 - (100 / (1 + rs))

    return df


def fetch_live_price(symbol):
    exchange = ccxt.kraken({"enableRateLimit": True})
    ticker = exchange.fetch_ticker(symbol)
    return float(ticker["last"] or ticker["close"])


def equity(mark_price):
    pos = st.session_state.position
    if pos is None:
        return st.session_state.cash
    return st.session_state.cash + pos["qty"] * mark_price


st.info(
    "Rules-based demo strategy, not an AI prediction system. "
    "Uses 15-minute EMA 9/21 and RSI signals. No real trades."
)

symbol = st.selectbox("Market", ["BTC/USD", "ETH/USD"])

try:
    df = fetch_data(symbol)
    last = df.iloc[-1]
    price = fetch_live_price(symbol)

    previous = st.session_state.previous_live_price
    price_change = f"${price - previous:+,.2f}" if previous is not None else None

    st.metric(f"{symbol} LIVE PRICE", f"${price:,.2f}", delta=price_change)
    st.session_state.previous_live_price = price
    st.caption("Live price refreshes every 5 seconds.")

    now = datetime.now(timezone.utc)
    elapsed = (now.minute % 15) * 60 + now.second
    remaining = 900 - elapsed
    minutes, seconds = divmod(remaining, 60)

    st.metric("Next 15-minute candle", f"{minutes:02d}:{seconds:02d}")

    candle_time = datetime.fromtimestamp(
        last["time"] / 1000, timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    st.caption(f"Latest candle: {candle_time}")

    fast_up = last["ema9"] > last["ema21"]
    rsi = float(last["rsi"]) if pd.notna(last["rsi"]) else 50.0

    signal = (
        "BUY" if fast_up and 45 <= rsi <= 68
        else "SELL / EXIT" if (not fast_up or rsi >= 75)
        else "WAIT"
    )

    st.subheader("Current strategy signal")
    st.write(f"**{signal}** • RSI: {rsi:.1f}")

    pos = st.session_state.position
    current_equity = equity(price)

    st.session_state.equity_peak = max(
        st.session_state.equity_peak, current_equity
    )

    drawdown = (
        st.session_state.equity_peak - current_equity
    ) / st.session_state.equity_peak

    daily_loss = max(
        0,
        (st.session_state.day_start_equity - current_equity)
        / st.session_state.day_start_equity
    )

    halted = drawdown >= MAX_DRAWDOWN or daily_loss >= DAILY_LOSS_LIMIT

    if pos:
        change = (price - pos["entry"]) / pos["entry"]

        if (
            change <= -STOP_LOSS
            or change >= TAKE_PROFIT
            or signal == "SELL / EXIT"
        ):
            exit_price = price * (1 - SLIPPAGE)
            proceeds = pos["qty"] * exit_price * (1 - FEE_RATE)
            pnl = proceeds - pos["cost"]

            st.session_state.cash += proceeds

            st.session_state.trades.append({
                "time": datetime.now(timezone.utc).strftime(
                    "%Y-%m-%d %H:%M UTC"
                ),
                "side": "SELL",
                "price": exit_price,
                "pnl": pnl
            })

            st.session_state.position = None
            st.success(f"Simulated position closed. P/L: ${pnl:.2f}")
            pos = None

    if pos is None and signal == "BUY" and not halted:
        spend = min(
            st.session_state.cash,
            current_equity * MAX_POSITION_FRACTION
        )

        if spend > 1:
            entry_price = price * (1 + SLIPPAGE)
            qty = (spend * (1 - FEE_RATE)) / entry_price

            st.session_state.cash -= spend

            st.session_state.position = {
                "entry": entry_price,
                "qty": qty,
                "cost": spend
            }

            st.session_state.trades.append({
                "time": datetime.now(timezone.utc).strftime(
                    "%Y-%m-%d %H:%M UTC"
                ),
                "side": "BUY",
                "price": entry_price,
                "pnl": 0.0
            })

            st.success(f"Simulated BUY opened using ${spend:.2f}.")

    pos = st.session_state.position
    current_equity = equity(price)

    c1, c2 = st.columns(2)
    c1.metric("Simulated cash", f"${st.session_state.cash:.2f}")
    c2.metric("Estimated equity", f"${current_equity:.2f}")

    st.write(
        "**Open position:**",
        "None" if pos is None
        else f"{pos['qty']:.6f} {symbol.split('/')[0]} at ${pos['entry']:,.2f}"
    )

    if halted:
        st.warning("Risk brake active. New simulated entries are paused.")

    st.line_chart(
        df.set_index(
            pd.to_datetime(df["time"], unit="ms", utc=True)
        )["close"]
    )

except Exception as exc:
    st.error("Could not load market data right now. Check your connection.")
    st.caption(f"Technical detail: {exc}")


# PERFORMANCE DASHBOARD
st.divider()
st.header("ECHO TRADER Performance")

closed_trades = [
    trade for trade in st.session_state.trades
    if trade["side"] == "SELL"
]

total_trades = len(closed_trades)
wins = [trade for trade in closed_trades if trade["pnl"] > 0]
losses = [trade for trade in closed_trades if trade["pnl"] < 0]

total_profit = sum(trade["pnl"] for trade in closed_trades)
win_rate = (len(wins) / total_trades * 100) if total_trades else 0
average_trade = total_profit / total_trades if total_trades else 0

a, b = st.columns(2)
a.metric("Realized P/L", f"${total_profit:+.2f}")
b.metric("Win rate", f"{win_rate:.1f}%")

c, d = st.columns(2)
c.metric("Closed trades", total_trades)
d.metric("Wins / Losses", f"{len(wins)} / {len(losses)}")

st.metric("Average P/L per closed trade", f"${average_trade:+.2f}")

if closed_trades:
    history = pd.DataFrame(closed_trades)
    history["cumulative_pnl"] = history["pnl"].cumsum()

    st.subheader("Cumulative trading results")
    st.line_chart(
        history.set_index("time")["cumulative_pnl"]
    )

    st.subheader("Closed trade history")
    display_history = history[["time", "price", "pnl"]].copy()
    display_history.columns = ["Time", "Exit price", "Profit / Loss"]
    st.dataframe(display_history, use_container_width=True)

else:
    st.info("No closed trades yet. Performance stats will appear here.")

st.caption(
    "Performance reflects this app session's simulated closed trades. "
    "It may reset if the app session restarts."
)

st.divider()

if st.button("Reset paper account to $50"):
    for key in [
        "cash",
        "position",
        "trades",
        "equity_peak",
        "day_start_equity",
        "previous_live_price"
    ]:
        st.session_state.pop(key, None)

    st.rerun()

st.caption(
    "Educational paper-trading prototype. Simulated results do not "
    "predict real trading performance. No broker connection."
)
