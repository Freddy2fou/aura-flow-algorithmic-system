# AURA FLOW — System Check

from engine.backtest_config import validate_config
from engine.data_validation import validate_market_data
from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade


def run_system_check(data):

    checks = {}

    # 1. Configuration
    try:
        checks["configuration"] = validate_config()
    except ValueError as error:
        checks["configuration"] = str(error)

    # 2. Données historiques
    validation = validate_market_data(data)

    checks["market_data"] = validation

    # 3. Scénario de test
    scenario = select_scenario(
        h4_bias="BULLISH",
        m15_direction="BULLISH",
        price_in_h4_zone=False,
        m1_confirmation="BULLISH"
    )

    checks["scenario_engine"] = (
        scenario["status"] == "ENTRY_CONFIRMED"
    )

    # 4. Filtre de risque
    setup = TradeSetup(
        direction="BUY",
        entry=100,
        stop_loss=99,
        structural_target=103
    )

    trade = validate_trade(setup)

    checks["trade_filter"] = trade["valid"]

    checks["ready"] = (
        checks["configuration"] is True
        and validation["valid"]
        and checks["scenario_engine"]
        and checks["trade_filter"]
    )

    return checks
