# AURA FLOW — Configuration
# Version 0.1.0

MARKET = "XAUUSD"

TIMEFRAMES = {
    "bias": "H4",
    "setup": "M15",
    "entry": "M1"
}

STRATEGY = {
    "require_m15_liquidity_sweep": True,
    "require_m15_mss": True,
    "require_m1_mss": True,
    "require_m1_bos": True,
    "confirm_with_candle_close": True
}

RISK = {
    "default_risk_percent": 1.0,
    "max_simultaneous_trades": 1
}

BACKTEST = {
    "initial_balance": 1000.0,
    "spread": 0.0,
    "commission": 0.0
}
