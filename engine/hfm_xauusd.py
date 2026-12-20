"""HFM XAUUSD contract sizing helpers.

Values are based on HFM's instrument-specific XAUUSD specification.
Balances and risk amounts MUST use the account's own currency:
USD for Premium, USC for Cent.
This module does not model spread, slippage, swaps, margin or execution.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from math import isfinite


@dataclass(frozen=True)
class XAUUSDContract:
    account_type: str
    account_currency: str
    tick_size: Decimal
    tick_value_per_lot: Decimal
    minimum_lot: Decimal
    lot_step: Decimal
    maximum_lot: Decimal


CONTRACTS = {
    "PREMIUM": XAUUSDContract(
        "PREMIUM", "USD", Decimal("0.01"), Decimal("1.00"),
        Decimal("0.01"), Decimal("0.01"), Decimal("60")
    ),
    "CENT": XAUUSDContract(
        "CENT", "USC", Decimal("0.01"), Decimal("1.00"),
        Decimal("0.01"), Decimal("0.01"), Decimal("200")
    ),
}


def _decimal(value, name):
    try:
        number = Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not number.is_finite():
        raise ValueError(f"{name} must be a finite number")
    return number


def get_xauusd_contract(account_type):
    key = str(account_type).strip().upper()
    if key not in CONTRACTS:
        raise ValueError("account_type must be PREMIUM or CENT")
    return CONTRACTS[key]


def calculate_xauusd_position_size(
    account_type, account_balance, risk_percent, entry_price, stop_loss
):
    """Return broker lot size rounded DOWN to the 0.01 lot step.

    For Cent, account_balance is in USC (not USD). The HFM XAUUSD
    product table's 0.01 USD tick value is converted to 1 USC per tick.
    Premium uses 1 USD per tick. No minimum-lot override is applied:
    if the risk budget cannot support 0.01 lot, the trade is rejected.
    """
    contract = get_xauusd_contract(account_type)
    balance = _decimal(account_balance, "account_balance")
    risk_pct = _decimal(risk_percent, "risk_percent")
    entry = _decimal(entry_price, "entry_price")
    stop = _decimal(stop_loss, "stop_loss")

    if balance <= 0:
        raise ValueError("account_balance must be positive")
    if not Decimal("0") < risk_pct <= Decimal("100"):
        raise ValueError("risk_percent must be between 0 and 100")
    if entry <= 0 or stop <= 0:
        raise ValueError("prices must be positive")

    stop_distance = abs(entry - stop)
    if stop_distance <= 0:
        raise ValueError("stop_loss cannot equal entry_price")

    risk_budget = balance * risk_pct / Decimal("100")
    ticks_to_stop = stop_distance / contract.tick_size
    loss_per_lot = ticks_to_stop * contract.tick_value_per_lot
    raw_lots = risk_budget / loss_per_lot
    lots = (raw_lots / contract.lot_step).to_integral_value(
        rounding=ROUND_DOWN
    ) * contract.lot_step

    if lots < contract.minimum_lot:
        raise ValueError("risk budget is below the minimum 0.01 lot")
    if lots > contract.maximum_lot:
        raise ValueError("calculated lot size exceeds HFM maximum")

    estimated_stop_loss = lots * loss_per_lot
    return {
        "account_type": contract.account_type,
        "account_currency": contract.account_currency,
        "risk_budget": float(risk_budget),
        "stop_distance": float(stop_distance),
        "lots": float(lots),
        "estimated_stop_loss": float(estimated_stop_loss),
        "unused_risk_budget": float(risk_budget - estimated_stop_loss),
        "tick_size": float(contract.tick_size),
        "tick_value_per_lot": float(contract.tick_value_per_lot),
        "costs_included": False,
    }


def calculate_xauusd_price_pnl(account_type, lots, price_change):
    """Convert a gold price move to account currency, before trading costs."""
    contract = get_xauusd_contract(account_type)
    volume = _decimal(lots, "lots")
    move = _decimal(price_change, "price_change")
    if volume <= 0 or volume > contract.maximum_lot:
        raise ValueError("lots outside allowed HFM range")
    if volume < contract.minimum_lot:
        raise ValueError("lots below HFM minimum")
    if volume % contract.lot_step != 0:
        raise ValueError("lots must respect the 0.01 lot step")
    ticks = move / contract.tick_size
    pnl = ticks * contract.tick_value_per_lot * volume
    return {
        "account_type": contract.account_type,
        "account_currency": contract.account_currency,
        "gross_pnl": float(pnl),
        "costs_included": False,
    }


def calculate_xauusd_execution_cost(account_type, lots, price_adjustment, commission=0):
    """Convert adverse price adjustments and commission into account currency.

    price_adjustment is a non-negative XAUUSD price distance (for example,
    spread or slippage). Commission is already expressed in account currency.
    The result is a cost magnitude; it does not infer quote basis or execution.
    """
    contract = get_xauusd_contract(account_type)
    volume = _decimal(lots, "lots")
    adjustment = _decimal(price_adjustment, "price_adjustment")
    fee = _decimal(commission, "commission")

    if volume < contract.minimum_lot or volume > contract.maximum_lot:
        raise ValueError("lots outside allowed HFM range")
    if volume % contract.lot_step != 0:
        raise ValueError("lots must respect the 0.01 lot step")
    if adjustment < 0:
        raise ValueError("price_adjustment must be non-negative")
    if fee < 0:
        raise ValueError("commission must be non-negative")

    ticks = adjustment / contract.tick_size
    price_cost = ticks * contract.tick_value_per_lot * volume
    total = price_cost + fee
    return {
        "account_type": contract.account_type,
        "account_currency": contract.account_currency,
        "price_cost": float(price_cost),
        "commission": float(fee),
        "total_cost": float(total),
        "costs_included": True,
    }
