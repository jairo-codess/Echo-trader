from __future__ import annotations
import pandas as pd
from src.risk import calculate_affordable_position_size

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

def _metrics(trades, curve, starting_cash):
    wins = [p for p in trades if p > 0]
    losses = [p for p in trades if p < 0]
    gross_profit, gross_loss = sum(wins), abs(sum(losses))
    peak, max_dd, streak, longest = float(starting_cash), 0.0, 0, 0
    for value in curve:
        peak = max(peak, float(value))
        if peak:
            max_dd = max(max_dd, (peak-float(value))/peak)
    for pnl in trades:
        streak = streak + 1 if pnl < 0 else 0
        longest = max(longest, streak)
    return {"closed_trades":len(trades), "wins":len(wins), "losses":len(losses),
            "win_rate":len(wins)/len(trades)*100 if trades else 0.0,
            "average_win":sum(wins)/len(wins) if wins else 0.0,
            "average_loss":sum(losses)/len(losses) if losses else 0.0,
            "profit_factor":gross_profit/gross_loss if gross_loss else (float("inf") if gross_profit else 0.0),
            "expectancy":sum(trades)/len(trades) if trades else 0.0,
            "max_consecutive_losses":longest, "max_drawdown":max_dd*100}

def run_backtest(df, starting_cash=50.0, fraction=.25, stop=.015, target=.025,
                 fee=.001, slip=.0005, risk_fraction=.005):
    """Long-only candle backtest with range-based protective exits and gap-aware fills."""
    data = add_indicators(df).reset_index(drop=True)
    cash, pos, trades, curve = float(starting_cash), None, [], []
    for i in range(22, len(data)):
        row = data.iloc[i]
        signal = get_signal(data.iloc[i-1])
        op, high, low = float(row["open"]), float(row["high"]), float(row["low"])
        if pos:
            stop_price, target_price = pos["entry"]*(1-stop), pos["entry"]*(1+target)
            reason, fill = None, None
            if op <= stop_price: reason, fill = "Stop-loss gap", op
            elif op >= target_price: reason, fill = "Take-profit gap", op
            elif low <= stop_price: reason, fill = "Stop-loss", stop_price
            elif high >= target_price: reason, fill = "Take-profit", target_price
            elif signal["action"] == "EXIT": reason, fill = "Strategy exit", op
            if reason:
                exit_price = fill*(1-slip)
                proceeds = pos["qty"]*exit_price*(1-fee)
                trades.append(proceeds-pos["cost"])
                cash += proceeds
                pos = None
        if pos is None and signal["action"] == "BUY":
            entry = op*(1+slip)
            sized = calculate_affordable_position_size(cash, cash, entry, entry*(1-stop),
                fee, risk_fraction, fraction)
            if sized["quantity"] > 0 and sized["total_cost"] > 1:
                cash -= sized["total_cost"]
                pos = {"entry":entry, "qty":sized["quantity"], "cost":sized["total_cost"]}
        curve.append(cash + (pos["qty"]*float(row["close"]) if pos else 0.0))
    final_price = float(data.iloc[-1]["close"]) if len(data) else 0.0
    final = cash + (pos["qty"]*final_price if pos else 0.0)
    return {"final_equity":final, "net_pnl":final-starting_cash, "equity_curve":curve,
            **_metrics(trades, curve, starting_cash)}
