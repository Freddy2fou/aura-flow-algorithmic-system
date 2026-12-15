# AURA FLOW — Entry Validation
# Version 0.1.0


def validate_entry(
    h4_bias,
    price_in_zone,
    m1_mss,
    m1_bos,
    mss_candle_closed,
    bos_candle_closed
):
    """
    Valide une entrée AURA FLOW sur M1.

    Conditions :
    - Prix dans une zone d'intérêt.
    - MSS confirmé à la clôture.
    - BOS distinct confirmé à la clôture.
    - Entrée dans le sens du biais H4.
    """

    if not price_in_zone:
        return False

    if not mss_candle_closed or not bos_candle_closed:
        return False

    if h4_bias == "BULLISH":
        return m1_mss == "BULLISH" and m1_bos == "BULLISH"

    if h4_bias == "BEARISH":
        return m1_mss == "BEARISH" and m1_bos == "BEARISH"

    return False
