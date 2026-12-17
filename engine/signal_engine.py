
# AURA FLOW — Signal Engine V6

from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade
from engine.structure_sequence import validate_mss_bos_sequence
from engine.m1_risk_levels import calculate_m1_stop_loss
from engine.market_structure import detect_market_structure


def generate_signal(
    h4_bias,
    m15_direction,
    price_in_h4_zone,
    m15_sweep,
    m1_mss,
    m1_bos,
    m1_sequence_valid=None,
    entry=None,
    stop_loss=None,
    structural_target=None,
    m1_data=None
):

    # 1. Déterminer la direction attendue
    direction = (
        h4_bias
        if price_in_h4_zone and m15_direction != h4_bias
        else m15_direction
    )

    # 2. Vérifier la séquence MSS puis BOS
    if m1_data is not None:

        if direction not in ("BULLISH", "BEARISH"):
            sequence_valid = False

        else:
            sequence_data = m1_data

            if not all(
                column in sequence_data.columns
                for column in ("mss", "bos")
            ):
                required = ("high", "low", "close")

                if all(
                    column in sequence_data.columns
                    for column in required
                ):
                    sequence_data = detect_market_structure(
                        sequence_data
                    )
                else:
                    sequence_data = None

            sequence_valid = (
                sequence_data is not None
                and validate_mss_bos_sequence(
                    sequence_data,
                    direction
                )
            )

            # La séquence validée alimente le scénario.
            if sequence_valid:
                m1_mss = direction
                m1_bos = direction

    else:
        sequence_valid = m1_sequence_valid is True

    if not sequence_valid:
        return {
            "signal": None,
            "status": "WAIT_FOR_M1_SEQUENCE",
            "reason": "Séquence MSS puis BOS non confirmée."
        }

    # 3. Sélection du scénario
    scenario = select_scenario(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=price_in_h4_zone,
        m15_sweep=m15_sweep,
        m1_mss=m1_mss,
        m1_bos=m1_bos
    )

    if scenario["status"] != "ENTRY_CONFIRMED":
        return {
            "signal": None,
            "status": scenario["status"],
            "reason": scenario["reason"]
        }

    # 4. Déterminer BUY ou SELL
    direction = (
        "BUY"
        if scenario["direction"] == "BULLISH"
        else "SELL"
    )

    # 5. Calcul automatique du Stop Loss M1
    if stop_loss is None and m1_data is not None:

        risk = calculate_m1_stop_loss(
            m1_data,
            direction
        )

        if risk["status"] != "STOP_LOSS_CONFIRMED":
            return {
                "signal": None,
                "status": risk["status"],
                "reason": (
                    "Aucun swing M1 confirmé "
                    "pour placer le Stop Loss."
                )
            }

        stop_loss = risk["stop_loss"]

    # 6. Vérifier les prix
    if any(value is None for value in (
        entry, stop_loss, structural_target
    )):
        return {
            "signal": None,
            "status": "INVALID_PRICES",
            "reason": "Prix d'entrée, stop ou cible manquant."
        }

    # 7. Valider le risque
    setup = TradeSetup(
        direction=direction,
        entry=entry,
        stop_loss=stop_loss,
        structural_target=structural_target
    )

    validation = validate_trade(setup)

    if not validation["valid"]:
        return {
            "signal": None,
            "status": "TRADE_REJECTED",
            "reason": validation["errors"]
        }

    # 8. Signal confirmé
    return {
        "signal": direction,
        "status": "ENTRY_CONFIRMED",
        "scenario": scenario["scenario"],
        "entry": entry,
        "stop_loss": stop_loss,
        "structural_target": structural_target,
        "risk_reward": validation["risk_reward"]
    }
