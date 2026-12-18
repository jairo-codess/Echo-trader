"""Position sizing helpers for simulated long trades.

These helpers calculate quantities only; they do not place orders.
"""

from __future__ import annotations


def calculate_position_size(
    equity: float,
    entry_price: float,
    stop_price: float,
    risk_fraction: float = 0.005,
    max_position_fraction: float = 0.25,
) -> dict[str, float]:
    """Return a capped long quantity based on account risk and stop distance."""
    values = (equity, entry_price, stop_price, risk_fraction, max_position_fraction)
    if any(value <= 0 for value in values):
        raise ValueError("All sizing inputs must be positive.")
    if stop_price >= entry_price:
        raise ValueError("For a long trade, stop_price must be below entry_price.")
    if risk_fraction > 1 or max_position_fraction > 1:
        raise ValueError("Risk and position fractions cannot exceed 1.")

    risk_budget = equity * risk_fraction
    risk_per_unit = entry_price - stop_price
    quantity_by_risk = risk_budget / risk_per_unit
    quantity_by_cap = (equity * max_position_fraction) / entry_price
    quantity = min(quantity_by_risk, quantity_by_cap)
    notional = quantity * entry_price

    return {
        "quantity": quantity,
        "notional": notional,
        "risk_budget": risk_budget,
        "estimated_stop_risk": quantity * risk_per_unit,
    }
