from __future__ import annotations
import pandas as pd

def add_indicators(df):
    out = df.copy()
    out["ema9"] = out["close"].ewm(span=9, adjust=False).mean()
    out["ema21"] = out["close"].ewm(span=21, adjust=False).mean()
    delta = out["close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    rs = gain / loss.replace(0, float("nan"))
    out["rsi"] = (100 - 100 / (1 + rs)).fillna(50)
    return out

def get_signal(row):
    fast, slow, rsi = float(row["ema9"]), float(row["ema21"]), float(row["rsi"])
    if fast > slow and 45 <= rsi <= 68:
        return {"action":"BUY","reason":"EMA 9 above EMA 21; RSI in entry range.","rsi":rsi}
    if fast < slow or rsi >= 75:
        return {"action":"EXIT","reason":"Trend weakened or RSI reached exit threshold.","rsi":rsi}
    return {"action":"WAIT","reason":"No qualifying setup.","rsi":rsi}

def run_backtest(df, starting_cash=50.0, fraction=.25, stop=.015, target=.025, fee=.001, slip=.0005):
    data = add_indicators(df).reset_index(drop=True)
    cash, pos, trades, curve = float(starting_cash), None, [], []
    for i in range(22, len(data)):
        row = data.iloc[i]
        signal = get_signal(data.iloc[i-1])
        price = float(row["open"])
        if pos:
            move = (price-pos["entry"])/pos["entry"]
            if move <= -stop or move >= target or signal["action"] == "EXIT":
                exit_price = price*(1-slip)
                proceeds = pos["qty"]*exit_price*(1-fee)
                trades.append(proceeds-pos["cost"])
                cash += proceeds
                pos = None
        if pos is None and signal["action"] == "BUY":
            current_equity = cash + (pos["qty"] * price if pos else 0.0)
            spend = min(cash, current_equity*fraction)
            if spend > 1:
                entry = price*(1+slip)
                qty = spend*(1-fee)/entry
                cash -= spend
                pos = {"entry":entry,"qty":qty,"cost":spend}
        curve.append(cash + (pos["qty"]*float(row["close"]) if pos else 0))
    final_price = float(data.iloc[-1]["close"]) if len(data) else 0
    final = cash + (pos["qty"]*final_price if pos else 0)
    wins = sum(1 for x in trades if x > 0)
    peak, max_dd = starting_cash, 0.0
    for value in curve:
        peak = max(peak, value)
        if peak:
            max_dd = max(max_dd, (peak-value)/peak)
    return {"final_equity":final,"net_pnl":final-starting_cash,"closed_trades":len(trades),
            "wins":wins,"losses":sum(1 for x in trades if x < 0),
            "win_rate":wins/len(trades)*100 if trades else 0,
            "max_drawdown":max_dd*100,"equity_curve":curve}
