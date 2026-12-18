import pandas as pd

from src.engine import add_indicators, get_signal, run_backtest


def sample_candles(count=80):
    close = [100 + i * 0.25 for i in range(count)]
    return pd.DataFrame({
        "time": [i * 900000 for i in range(count)],
        "open": close,
        "high": [x + 1 for x in close],
        "low": [x - 1 for x in close],
        "close": close,
        "volume": [10.0] * count,
    })


def test_indicators_add_expected_columns():
    result = add_indicators(sample_candles())
    assert {"ema9", "ema21", "rsi"}.issubset(result.columns)
    assert result[["ema9", "ema21", "rsi"]].tail(1).notna().all().all()


def test_signal_has_supported_action():
    result = add_indicators(sample_candles())
    signal = get_signal(result.iloc[-1])
    assert signal["action"] in {"BUY", "EXIT", "WAIT"}
    assert 0 <= signal["rsi"] <= 100


def test_backtest_returns_performance_metrics():
    result = run_backtest(sample_candles())
    assert "final_equity" in result
    assert "net_pnl" in result
    assert "max_drawdown" in result
    assert result["final_equity"] > 0
