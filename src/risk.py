"""Position sizing helpers for simulated long trades only."""
from __future__ import annotations

def calculate_position_size(equity, entry_price, stop_price, risk_fraction=0.005, max_position_fraction=0.25):
    values = (equity, entry_price, stop_price, risk_fraction, max_position_fraction)
    if any(value <= 0 for value in values):
        raise ValueError("All sizing inputs must be positive.")
    if stop_price >= entry_price:
        raise ValueError("For a long trade, stop_price must be below entry_price.")
    if risk_fraction > 1 or max_position_fraction > 1:
        raise ValueError("Risk and position fractions cannot exceed 1.")
    risk_budget = equity * risk_fraction
    risk_per_unit = entry_price - stop_price
    quantity = min(risk_budget / risk_per_unit, equity * max_position_fraction / entry_price)
    return {"quantity": quantity, "notional": quantity * entry_price,
            "risk_budget": risk_budget, "estimated_stop_risk": quantity * risk_per_unit}

def calculate_affordable_position_size(equity, cash, entry_price, stop_price, fee_rate=0.001,
                                       risk_fraction=0.005, max_position_fraction=0.25):
    if cash <= 0 or fee_rate < 0:
        raise ValueError("Cash must be positive and fee rate cannot be negative.")
    sized = calculate_position_size(equity, entry_price, stop_price, risk_fraction, max_position_fraction)
    quantity = min(sized["quantity"], cash / (entry_price * (1 + fee_rate)))
    notional = quantity * entry_price
    return {**sized, "quantity": quantity, "notional": notional,
            "total_cost": notional * (1 + fee_rate),
            "estimated_stop_risk": quantity * (entry_price - stop_price)}
