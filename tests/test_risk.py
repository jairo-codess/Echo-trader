import pytest

from src.risk import calculate_position_size


def test_position_size_respects_risk_budget_and_notional_cap():
    result = calculate_position_size(
        equity=1000,
        entry_price=100,
        stop_price=98,
        risk_fraction=0.01,
        max_position_fraction=0.25,
    )

    # The 25% notional cap binds before the full risk budget is used.
    assert result["quantity"] == pytest.approx(2.5)
    assert result["notional"] == pytest.approx(250)
    assert result["estimated_stop_risk"] == pytest.approx(5)


def test_position_size_is_capped_when_risk_budget_allows_too_large_position():
    result = calculate_position_size(
        equity=1000,
        entry_price=100,
        stop_price=99.9,
        risk_fraction=0.01,
        max_position_fraction=0.25,
    )

    assert result["notional"] <= 250
    assert result["estimated_stop_risk"] <= 10


@pytest.mark.parametrize(
    "kwargs",
    [
        {"equity": 0, "entry_price": 100, "stop_price": 99},
        {"equity": 1000, "entry_price": 0, "stop_price": 99},
        {"equity": 1000, "entry_price": 100, "stop_price": 100},
        {"equity": 1000, "entry_price": 100, "stop_price": 101},
        {"equity": 1000, "entry_price": 100, "stop_price": 99, "risk_fraction": 1.1},
    ],
)
def test_position_size_rejects_invalid_inputs(kwargs):
    with pytest.raises(ValueError):
        calculate_position_size(**kwargs)
