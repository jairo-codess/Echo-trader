import pytest
from src.risk import calculate_position_size, calculate_affordable_position_size

def test_position_size_respects_risk_budget_and_notional_cap():
    result = calculate_position_size(1000, 100, 98, .01, .25)
    assert result["quantity"] == pytest.approx(2.5)
    assert result["notional"] == pytest.approx(250)
    assert result["estimated_stop_risk"] == pytest.approx(5)

def test_affordable_size_includes_fee_and_cash_limit():
    result = calculate_affordable_position_size(50, 5, 10, 9.85, .01, .005, .25)
    assert result["total_cost"] <= 5
    assert result["estimated_stop_risk"] <= .25

@pytest.mark.parametrize("kwargs", [
    {"equity":0, "entry_price":100, "stop_price":99},
    {"equity":1000, "entry_price":0, "stop_price":99},
    {"equity":1000, "entry_price":100, "stop_price":100},
    {"equity":1000, "entry_price":100, "stop_price":101},
    {"equity":1000, "entry_price":100, "stop_price":99, "risk_fraction":1.1},
])
def test_invalid_sizing_inputs(kwargs):
    with pytest.raises(ValueError):
        calculate_position_size(**kwargs)
