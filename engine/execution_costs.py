"""Explicit, side-aware execution price adjustments for backtest research.

This module is deliberately standalone: the historical engine does not use it
until quote basis, spread units and broker cost inputs are verified.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class ExecutionCostConfig:
    quote_basis: str
    spread_source: str = "NONE"
    spread_unit: str = "PRICE"
    point_size: float = None
    slippage_price: float = 0.0
    commission_per_lot_per_side: float = 0.0

    def __post_init__(self):
        basis = str(self.quote_basis).upper()
        source = str(self.spread_source).upper()
        unit = str(self.spread_unit).upper()
        if basis not in {"BID", "ASK", "MID"}:
            raise ValueError("quote_basis must be BID, ASK or MID")
        if source not in {"HISTORICAL", "SCENARIO", "NONE"}:
            raise ValueError("spread_source must be HISTORICAL, SCENARIO or NONE")
        if unit not in {"PRICE", "POINTS"}:
            raise ValueError("spread_unit must be PRICE or POINTS")
        if source == "NONE" and unit == "POINTS":
            raise ValueError("point spread requires a non-NONE spread source")
        if unit == "POINTS":
            if self.point_size is None or not _finite_positive(self.point_size):
                raise ValueError("point_size must be positive when spread_unit is POINTS")
        elif self.point_size is not None and not _finite_positive(self.point_size):
            raise ValueError("point_size must be positive when supplied")
        for name in ("slippage_price", "commission_per_lot_per_side"):
            value = getattr(self, name)
            if not _finite_nonnegative(value):
                raise ValueError(f"{name} must be finite and non-negative")
        object.__setattr__(self, "quote_basis", basis)
        object.__setattr__(self, "spread_source", source)
        object.__setattr__(self, "spread_unit", unit)


def _finite_nonnegative(value):
    try:
        return isfinite(float(value)) and float(value) >= 0
    except (TypeError, ValueError, OverflowError):
        return False


def _finite_positive(value):
    try:
        return isfinite(float(value)) and float(value) > 0
    except (TypeError, ValueError, OverflowError):
        return False


def _spread_in_price(config, spread):
    if config.spread_source == "NONE":
        if spread not in (None, 0, 0.0):
            raise ValueError("spread supplied while spread_source is NONE")
        return 0.0
    if not _finite_nonnegative(spread):
        raise ValueError("a finite non-negative spread is required")
    value = float(spread)
    return value * float(config.point_size) if config.spread_unit == "POINTS" else value


def calculate_execution(config, order_side, reference_price, lots, spread=None):
    """Return an auditable executable price and per-fill commission.

    order_side is the actual order being sent: BUY or SELL. Spread and
    slippage worsen that order price. This function does not convert price
    movement into account-currency PnL; that requires verified contract data.
    """
    if not isinstance(config, ExecutionCostConfig):
        raise ValueError("config must be an ExecutionCostConfig")
    side = str(order_side).upper()
    if side not in {"BUY", "SELL"}:
        raise ValueError("order_side must be BUY or SELL")
    if not _finite_positive(reference_price) or not _finite_positive(lots):
        raise ValueError("reference_price and lots must be finite and positive")
    spread_price = _spread_in_price(config, spread)
    half_spread = spread_price / 2.0
    if config.quote_basis == "BID":
        spread_adjustment = spread_price if side == "BUY" else 0.0
    elif config.quote_basis == "ASK":
        spread_adjustment = 0.0 if side == "BUY" else -spread_price
    else:
        spread_adjustment = half_spread if side == "BUY" else -half_spread
    slippage_adjustment = config.slippage_price if side == "BUY" else -config.slippage_price
    signed_adjustment = spread_adjustment + slippage_adjustment
    executed_price = float(reference_price) + signed_adjustment
    if not isfinite(executed_price) or executed_price <= 0:
        raise ValueError("execution adjustments produce an invalid price")
    commission = float(config.commission_per_lot_per_side) * float(lots)
    return {
        "order_side": side,
        "reference_price": float(reference_price),
        "executed_price": executed_price,
        "spread_price": spread_price,
        "spread_adjustment": spread_adjustment,
        "slippage_adjustment": slippage_adjustment,
        "commission": commission,
        "lots": float(lots),
        "spread_source": config.spread_source,
        "quote_basis": config.quote_basis,
        "costs_included_in_cash_pnl": False,
    }
