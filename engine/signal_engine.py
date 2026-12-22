# AURA FLOW — Signal Engine V7

from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade
from engine.structure_sequence import validate_m1_sweep_mss_bos_sequence
from engine.m1_risk_levels import calculate_m1_stop_loss
from engine.market_structure import detect_market_structure
from engine.targets import identify_structural_target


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
    m1_data=None,
    h4_data=None,
    m15_data=None,
    m1_sequence_data=None,
    confirmed_direction=None,
    setup_type=None
):

    # 1. La direction ne peut jamais contourner les règles H4/M15.
    if h4_bias not in ("BULLISH", "BEARISH") or m15_direction not in ("BULLISH", "BEARISH"):
        return {
            "signal": None,
            "status": "WAIT",
            "reason": "Biais H4 ou direction M15 invalide."
        }

    if h4_bias != m15_direction and price_in_h4_zone:
        return {
            "signal": None,
            "status": "NO_TRADE_H4_ZONE",
            "reason": "H4 et M15 sont opposés dans une zone H4 : aucun trade."
        }

    official_direction = m15_direction
    if confirmed_direction is not None and confirmed_direction != official_direction:
        return {
            "signal": None,
            "status": "CONFIRMED_DIRECTION_CONFLICT",
            "reason": "La direction fournie contredit les règles officielles H4/M15."
        }

    # 2. Vérifier la séquence MSS puis BOS sur M1.
    if m1_data is not None:

        direction = official_direction

        if direction not in ("BULLISH", "BEARISH"):
            sequence_valid = False

        else:
            # La séquence MSS→BOS peut être limitée aux bougies postérieures
            # au balayage M15, sans réduire l'historique utilisé pour le SL.
            sequence_data = (
                m1_sequence_data
                if m1_sequence_data is not None
                else m1_data
            )
            has_precomputed_m1_structure = all(
                column in sequence_data.columns
                for column in ("mss", "bos")
            )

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

            # Une séquence pré-calculée sans OHLC ne permet pas de vérifier
            # que le marché reste exploitable après le BOS : refus conservateur.
            has_price_context = all(
                column in m1_data.columns for column in ("high", "low", "close")
            )
            sequence_valid = (
                sequence_data is not None
                and not sequence_data.empty
                and has_price_context
                and validate_m1_sweep_mss_bos_sequence(sequence_data, direction)
            )

            if sequence_valid:
                m1_mss = direction
                m1_bos = direction

    else:
        # Aucun booléen externe ne peut remplacer la preuve OHLC du sweep M1.
        sequence_valid = False

    if not sequence_valid:
        return {
            "signal": None,
            "status": "WAIT_FOR_M1_SEQUENCE",
            "reason": "Séquence sweep M1 directionnel puis MSS et BOS non confirmée."
        }

    # 2. Sélection du scénario. Le routeur AURA FLOW peut fournir
    # une direction déjà confirmée par la séquence H4/M15/M1.
    if confirmed_direction is not None:
        if confirmed_direction not in ("BULLISH", "BEARISH"):
            return {
                "signal": None,
                "status": "INVALID_CONFIRMED_DIRECTION",
                "reason": "Direction AURA FLOW confirmée invalide."
            }
        scenario = {
            "scenario": setup_type or "AURA_FLOW_CONFIRMED",
            "direction": confirmed_direction,
            "status": "ENTRY_CONFIRMED",
            "reason": "Chemin AURA FLOW confirmé par le routeur."
        }
    else:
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

    direction = scenario["direction"]

    # 3. Déterminer BUY ou SELL
    trade_direction = (
        "BUY" if direction == "BULLISH" else "SELL"
    )

    # 4. Calcul automatique du Stop Loss M1
    if stop_loss is None and m1_data is not None:

        risk = calculate_m1_stop_loss(
            m1_data,
            trade_direction
        )

        if risk["status"] != "STOP_LOSS_CONFIRMED":
            return {
                "signal": None,
                "status": risk["status"],
                "reason": "Aucun swing M1 confirmé pour le Stop Loss."
            }

        stop_loss = risk["stop_loss"]

    # 5. Choisir le timeframe de la cible
    target_timeframe = (
        "H4"
        if (
            scenario["scenario"] == "H4_ZONE_REVERSAL"
            or (
                confirmed_direction is not None
                and price_in_h4_zone
                and confirmed_direction != h4_bias
            )
        )
        else "M15"
    )

    target_data = (
        h4_data
        if target_timeframe == "H4"
        else m15_data
    )

    # 6. Calculer automatiquement la cible structurelle
    if structural_target is None:

        if target_data is None:
            return {
                "signal": None,
                "status": "WAIT_FOR_STRUCTURAL_TARGET",
                "reason": (
                    "Historique "
                    + target_timeframe
                    + " nécessaire pour calculer la cible."
                )
            }

        target_result = identify_structural_target(
            target_data,
            direction
        )

        if target_result["status"] != "STRUCTURAL_TARGET_CONFIRMED":
            return {
                "signal": None,
                "status": "WAIT_FOR_STRUCTURAL_TARGET",
                "reason": target_result.get(
                    "reason",
                    "Cible structurelle non confirmée."
                ),
                "target_timeframe": target_timeframe
            }

        structural_target = target_result["target"]

    # 7. Vérifier les prix
    if any(value is None for value in (
        entry,
        stop_loss,
        structural_target
    )):
        return {
            "signal": None,
            "status": "INVALID_PRICES",
            "reason": "Prix d'entrée, Stop Loss ou cible manquant."
        }

    # 8. Valider le risque
    setup = TradeSetup(
        direction=trade_direction,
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

    # 9. Signal confirmé
    return {
        "signal": trade_direction,
        "status": "ENTRY_CONFIRMED",
        "scenario": scenario["scenario"],
        "entry": entry,
        "stop_loss": stop_loss,
        "structural_target": structural_target,
        "target_timeframe": target_timeframe,
        "risk_reward": validation["risk_reward"]
    }
