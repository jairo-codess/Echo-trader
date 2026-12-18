import pandas as pd
from src.engine import add_indicators, get_signal, run_backtest

def sample_candles(count=100, step=.25):
    close = [100+i*step for i in range(count)]
    return pd.DataFrame({"time":[i*900000 for i in range(count)], "open":close,
        "high":[x+1 for x in close], "low":[x-1 for x in close],
        "close":close, "volume":[10.0]*count})

def test_indicators_and_signal():
    result = add_indicators(sample_candles())
    assert {"ema9","ema21","rsi"}.issubset(result.columns)
    signal = get_signal(result.iloc[-1])
    assert signal["action"] in {"BUY","EXIT","WAIT"}
    assert 0 <= signal["rsi"] <= 100

def test_backtest_exposes_performance_metrics():
    result = run_backtest(sample_candles())
    assert result["final_equity"] > 0
    assert result["max_drawdown"] >= 0
    assert "profit_factor" in result and "expectancy" in result
    assert "max_consecutive_losses" in result

def test_flat_and_declining_market_stress():
    for frame in (sample_candles(step=0), sample_candles(step=-.5)):
        result = run_backtest(frame)
        assert result["final_equity"] > 0
        assert result["max_drawdown"] >= 0
        assert len(result["equity_curve"]) == len(frame)-22
