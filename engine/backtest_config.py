# AURA FLOW — Backtest Configuration
# Version 1.1.0

from math import isfinite
import os

INITIAL_BALANCE = float(os.getenv("AURA_FLOW_INITIAL_BALANCE", "1000.0"))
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
    """Valide les paramètres avant tout calcul de backtest."""
    errors = []
    numeric_values = {
        "INITIAL_BALANCE": INITIAL_BALANCE,
        "RISK_PERCENT": RISK_PERCENT,
        "MINIMUM_STRUCTURAL_RR": MINIMUM_STRUCTURAL_RR,
        "BREAK_EVEN_AT_R": BREAK_EVEN_AT_R,
        "PARTIAL_CLOSE_AT_R": PARTIAL_CLOSE_AT_R,
        "PARTIAL_CLOSE_PERCENT": PARTIAL_CLOSE_PERCENT,
        "FINAL_TARGET_R": FINAL_TARGET_R,
        "SPREAD_POINTS": SPREAD_POINTS,
        "SLIPPAGE_POINTS": SLIPPAGE_POINTS,
        "COMMISSION_PER_LOT": COMMISSION_PER_LOT,
    }

    converted = {}
    for name, value in numeric_values.items():
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{name} doit être un nombre fini.")
            continue
        if not isfinite(number):
            errors.append(f"{name} doit être un nombre fini.")
        else:
            converted[name] = number

    if "INITIAL_BALANCE" in converted and converted["INITIAL_BALANCE"] <= 0:
        errors.append("Solde initial invalide.")
    if "RISK_PERCENT" in converted and not 0 < converted["RISK_PERCENT"] <= 100:
        errors.append("Pourcentage de risque invalide.")
    if (
        "MINIMUM_STRUCTURAL_RR" in converted
        and converted["MINIMUM_STRUCTURAL_RR"] < 2
    ):
        errors.append("La cible structurelle minimale doit être de 2R.")
    if (
        "PARTIAL_CLOSE_PERCENT" in converted
        and not 0 < converted["PARTIAL_CLOSE_PERCENT"] < 100
    ):
        errors.append("Pourcentage de clôture partielle invalide.")

    for name in ("SPREAD_POINTS", "SLIPPAGE_POINTS", "COMMISSION_PER_LOT"):
        if name in converted and converted[name] < 0:
            errors.append(f"{name} ne peut pas être négatif.")

    if (
        "BREAK_EVEN_AT_R" in converted
        and converted["BREAK_EVEN_AT_R"] <= 0
    ):
        errors.append("Le seuil break-even doit être positif.")
    if (
        "PARTIAL_CLOSE_AT_R" in converted
        and "BREAK_EVEN_AT_R" in converted
        and converted["PARTIAL_CLOSE_AT_R"] <= converted["BREAK_EVEN_AT_R"]
    ):
        errors.append("La prise partielle doit être après le break-even.")
    if (
        "FINAL_TARGET_R" in converted
        and "PARTIAL_CLOSE_AT_R" in converted
        and converted["FINAL_TARGET_R"] <= converted["PARTIAL_CLOSE_AT_R"]
    ):
        errors.append("La cible finale doit être après la prise partielle.")

    if (
        isinstance(MAX_SIMULTANEOUS_TRADES, bool)
        or not isinstance(MAX_SIMULTANEOUS_TRADES, int)
        or MAX_SIMULTANEOUS_TRADES != 1
    ):
        errors.append(
            "Cette version du runner ne gère qu'une seule position simultanée."
        )

    if (
        not isinstance(TIMEFRAMES, (list, tuple))
        or not all(isinstance(item, str) for item in TIMEFRAMES)
        or len(TIMEFRAMES) != len(set(TIMEFRAMES))
        or not {"H4", "M15", "M1"}.issubset(set(TIMEFRAMES))
    ):
        errors.append("Les unités de temps H4, M15 et M1 doivent être présentes une seule fois.")

    if errors:
        raise ValueError(errors)
    return True
