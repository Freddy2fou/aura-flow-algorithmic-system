
# AURA FLOW — Backtest Configuration
# Version 1.0.0

INITIAL_BALANCE = 1000.0

RISK_PERCENT = 1.0

MARKET = "XAUUSD"

TIMEFRAMES = ["H4", "M15", "M1"]

MINIMUM_STRUCTURAL_RR = 2.0

BREAK_EVEN_AT_R = 1.0

PARTIAL_CLOSE_AT_R = 2.0

PARTIAL_CLOSE_PERCENT = 50.0

FINAL_TARGET_R = 3.0

MAX_SIMULTANEOUS_TRADES = 1

SPREAD_POINTS = 0.0

SLIPPAGE_POINTS = 0.0

COMMISSION_PER_LOT = 0.0


def validate_config():

    errors = []

    if INITIAL_BALANCE <= 0:
        errors.append("Solde initial invalide.")

    if not 0 < RISK_PERCENT <= 100:
        errors.append("Pourcentage de risque invalide.")

    if MINIMUM_STRUCTURAL_RR < 2:
        errors.append(
            "La cible structurelle minimale doit être de 2R."
        )

    if not 0 < PARTIAL_CLOSE_PERCENT < 100:
        errors.append(
            "Pourcentage de clôture partielle invalide."
        )

    if MAX_SIMULTANEOUS_TRADES < 1:
        errors.append("Nombre de positions invalide.")

    if errors:
        raise ValueError(errors)

    return True
