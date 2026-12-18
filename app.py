from datetime import datetime, timezone
import pandas as pd
import streamlit as st
import ccxt
from streamlit_autorefresh import st_autorefresh
from src.engine import add_indicators, get_signal, run_backtest
from src.storage import load_state, save_state
from src.risk import calculate_affordable_position_size

st.set_page_config(page_title="ECHO TRADER 2", page_icon="📈", layout="wide")
st.title("ECHO TRADER 2")
st.caption("Paper trading only • $50 simulated starting balance • No live orders")
st_autorefresh(interval=15000, key="echo_refresh")

STARTING_CASH, FRACTION = 50.0, .25
RISK_FRACTION = .005
STOP, TARGET, DAILY_LIMIT, MAX_DD = .015, .025, .03, .10
FEE, SLIPPAGE = .001, .0005
MARKETS = ["BTC/USD", "ETH/USD"]

def fresh_state():
    return {"cash":50.0,"position":None,"trades":[],"equity_peak":50.0,
            "day_start_equity":50.0,"day_key":datetime.now(timezone.utc).date().isoformat(),
            "bot_running":False,"last_candle":{},"alerts":["Fresh $50 paper account created."]}

if "echo_state" not in st.session_state:
    saved,msg=load_state()
    st.session_state.echo_state=saved if isinstance(saved,dict) else fresh_state()
    st.session_state.storage_message=msg
state=st.session_state.echo_state
for key,value in fresh_state().items(): state.setdefault(key,value)

def alert(message):
    state["alerts"].insert(0,datetime.now(timezone.utc).strftime("%H:%M:%S UTC")+" — "+message)
    state["alerts"]=state["alerts"][:50]

def persist():
    ok,msg=save_state(state)
    st.session_state.storage_message=msg
    return ok

@st.cache_data(ttl=20,show_spinner=False)
def candles(symbol):
    ex=ccxt.kraken({"enableRateLimit":True,"timeout":15000})
    raw=ex.fetch_ohlcv(symbol,timeframe="15m",limit=250)
    frame=pd.DataFrame(raw,columns=["time","open","high","low","close","volume"])
    return add_indicators(frame)

@st.cache_data(ttl=5,show_spinner=False)
def ticker(symbol):
    ex=ccxt.kraken({"enableRateLimit":True,"timeout":15000})
    result=ex.fetch_ticker(symbol)
    return float(result.get("last") or result.get("close"))

def equity(price):
    pos=state.get("position")
    return float(state["cash"])+(pos["qty"]*price if pos else 0.0)

def close_position(price,reason):
    pos=state.get("position")
    if not pos: return
    exit_price=price*(1-SLIPPAGE)
    proceeds=pos["qty"]*exit_price*(1-FEE)
    pnl=proceeds-pos["cost"]
    state["cash"]+=proceeds
    state["trades"].append({"time":datetime.now(timezone.utc).isoformat(),"symbol":pos["symbol"],
        "side":"CLOSE","entry":pos["entry"],"price":exit_price,"qty":pos["qty"],
        "pnl":pnl,"reason":reason,"status":"closed"})
    state["position"]=None
    alert(f"{pos['symbol']} closed ({reason}); P/L USD {pnl:+.2f}")

# Controls
left,middle,right=st.columns([1,1,2])
with left:
    if st.button("▶ Start bot",type="primary",use_container_width=True,disabled=state["bot_running"]):
        state["bot_running"]=True; alert("Paper bot started."); persist(); st.rerun()
with middle:
    if st.button("■ Stop bot",use_container_width=True,disabled=not state["bot_running"]):
        state["bot_running"]=False; alert("Bot paused; open position remains monitored."); persist(); st.rerun()
with right:
    st.metric("Bot status","RUNNING" if state["bot_running"] else "STOPPED")

st.info("Rules-based paper system, not an AI prediction model. Bot starts stopped. No real orders, broker connection, or leverage.")

# Market scanner
st.header("Market scanner")
frames,prices,scan={}, {}, []
for market in MARKETS:
    try:
        frame=candles(market); price=ticker(market)
        frames[market],prices[market]=frame,price
        row=frame.iloc[-2] if len(frame)>1 else frame.iloc[-1]
        signal=get_signal(row)
        scan.append({"Market":market,"Live price":price,"Signal":signal["action"],
                     "RSI":round(signal["rsi"],1),
                     "Trend":"Bullish" if row["ema9"]>row["ema21"] else "Bearish"})
    except Exception as exc:
        st.warning(f"{market} data unavailable: {exc}")
if scan: st.dataframe(pd.DataFrame(scan),use_container_width=True,hide_index=True)

selected=st.selectbox("Market details",MARKETS)
if selected in frames:
    frame,price=frames[selected],prices[selected]
    row=frame.iloc[-2] if len(frame)>1 else frame.iloc[-1]
    signal=get_signal(row)
    candle_id=str(int(row["time"]))
    # Monitor protective exits on every refresh, not just once per candle.
    open_pos=state.get("position")
    if open_pos and open_pos["symbol"] in prices:
        position_price=prices[open_pos["symbol"]]
        move=(position_price-open_pos["entry"])/open_pos["entry"]
        if move<=-STOP: close_position(position_price,"Stop-loss")
        elif move>=TARGET: close_position(position_price,"Take-profit")
    if state["last_candle"].get(selected)!=candle_id:
        state["last_candle"][selected]=candle_id
        open_pos=state.get("position")
        portfolio_mark=prices.get(open_pos["symbol"], price) if open_pos else price
        current=equity(portfolio_mark)
        today=datetime.now(timezone.utc).date().isoformat()
        if state["day_key"]!=today:
            state["day_key"]=today; state["day_start_equity"]=current
            alert("Daily risk baseline reset (UTC).")
        state["equity_peak"]=max(float(state["equity_peak"]),current)
        dd=(state["equity_peak"]-current)/state["equity_peak"] if state["equity_peak"] else 0
        daily=max(0,(state["day_start_equity"]-current)/state["day_start_equity"]) if state["day_start_equity"] else 0
        halted=dd>=MAX_DD or daily>=DAILY_LIMIT
        pos=state.get("position")
        if pos and pos["symbol"]==selected and signal["action"]=="EXIT":
            close_position(price,"Strategy exit")
        if state["bot_running"] and not halted and state.get("position") is None and signal["action"]=="BUY":
            entry=price*(1+SLIPPAGE)
            sizing=calculate_affordable_position_size(
                equity=current, cash=float(state["cash"]), entry_price=entry,
                stop_price=entry*(1-STOP), fee_rate=FEE,
                risk_fraction=RISK_FRACTION, max_position_fraction=FRACTION,
            )
            spend=sizing["total_cost"]
            qty=sizing["quantity"]
            if qty>0 and spend>1:
                state["cash"]-=spend
                state["position"]={"symbol":selected,"entry":entry,"qty":qty,"cost":spend}
                state["trades"].append({"time":datetime.now(timezone.utc).isoformat(),"symbol":selected,
                    "side":"OPEN","entry":entry,"price":entry,"qty":qty,"pnl":0.0,
                    "reason":signal["reason"],"status":"open"})
                alert(f"{selected} paper BUY opened at USD {entry:,.2f}")
        if halted and state["bot_running"]:
            state["bot_running"]=False; alert("Risk brake paused new entries.")
    a,b,c=st.columns(3)
    a.metric(f"{selected} live price",f"USD {price:,.2f}")
    b.metric("Signal",signal["action"])
    c.metric("RSI",f"{signal['rsi']:.1f}")
    st.caption(signal["reason"])
    chart=frame.tail(100).copy()
    chart["datetime"]=pd.to_datetime(chart["time"],unit="ms",utc=True)
    st.line_chart(chart.set_index("datetime")[["close","ema9","ema21"]])

# Portfolio
st.header("Paper portfolio")
pos=state.get("position")
mark=prices.get(pos["symbol"],0) if pos else prices.get(selected,0)
total_equity=equity(mark) if mark else float(state["cash"])
daily_pnl=total_equity-float(state["day_start_equity"])
a,b,c,d=st.columns(4)
a.metric("Cash",f"USD {state['cash']:.2f}")
b.metric("Estimated equity",f"USD {total_equity:.2f}")
c.metric("Open P/L",f"USD {total_equity-state['cash']:+.2f}")
d.metric("Daily P/L",f"USD {daily_pnl:+.2f}")
if pos: st.write(f"Open: {pos['symbol']} • {pos['qty']:.6f} units • entry USD {pos['entry']:,.2f}")
else: st.write("Open position: None")
st.caption("Risk controls: 0.5% equity risk per trade • 25% max position • 1.5% stop-loss • 2.5% take-profit • 3% daily loss brake • 10% max drawdown brake.")

# Journal and stats
st.header("Trade journal & performance")
closed=[t for t in state["trades"] if t.get("status")=="closed"]
pnls=[float(t.get("pnl",0)) for t in closed]
wins=[p for p in pnls if p>0]
net=sum(pnls)
x1,x2,x3,x4=st.columns(4)
x1.metric("Realized P/L",f"USD {net:+.2f}")
x2.metric("Closed trades",len(closed))
x3.metric("Win rate",f"{len(wins)/len(closed)*100 if closed else 0:.1f}%")
x4.metric("Average trade",f"USD {net/len(closed) if closed else 0:+.2f}")
if state["trades"]:
    st.dataframe(pd.DataFrame(state["trades"][::-1]),use_container_width=True,hide_index=True)
    st.download_button("Download trade journal CSV",pd.DataFrame(state["trades"]).to_csv(index=False).encode(),
                       "echo_trade_journal.csv","text/csv")
else: st.info("No paper trades yet.")

# Backtesting
st.header("Strategy backtest")
st.caption("Prior-candle signals execute at the next candle open. Fees and slippage are included; historical results are not predictions.")
if st.button("Run BTC/USD backtest"):
    try: st.session_state.backtest=run_backtest(candles("BTC/USD"),STARTING_CASH,FRACTION,STOP,TARGET,FEE,SLIPPAGE)
    except Exception as exc: st.error(f"Backtest failed: {exc}")
if "backtest" in st.session_state:
    result=st.session_state.backtest
    q1,q2,q3,q4=st.columns(4)
    q1.metric("Final equity",f"USD {result['final_equity']:.2f}")
    q2.metric("Net P/L",f"USD {result['net_pnl']:+.2f}")
    q3.metric("Win rate",f"{result['win_rate']:.1f}%")
    q4.metric("Max drawdown",f"{result['max_drawdown']:.1f}%")
    q5,q6,q7=st.columns(3)
    q5.metric("Profit factor",f"{result['profit_factor']:.2f}" if result["profit_factor"] != float("inf") else "∞")
    q6.metric("Trade expectancy",f"USD {result['expectancy']:+.2f}")
    q7.metric("Longest losing streak",result["max_consecutive_losses"])

# Alerts and persistence
st.header("Alerts")
for item in state["alerts"][:12]: st.write("• "+item)
with st.expander("Storage status"): st.write(st.session_state.storage_message)

with st.expander("Danger zone — reset paper account"):
    st.warning("Reset replaces saved balance and trade history with a fresh $50 account.")
    confirmed=st.checkbox("I understand this deletes my saved paper history.")
    if st.button("Reset account to $50",disabled=not confirmed):
        state.clear(); state.update(fresh_state()); persist()
        st.session_state.pop("backtest",None); st.rerun()

st.session_state.storage_message=save_state(state)[1]
st.caption("Paper trading only. No broker API, live orders, leverage, or real-money execution.")
