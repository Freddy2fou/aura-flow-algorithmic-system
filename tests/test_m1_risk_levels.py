
import pandas as pd
import pytest

from engine.m1_risk_levels import calculate_m1_stop_loss


def make_data():
    return pd.DataFrame({
        "high": [12, 13, 14, 15, 13, 12, 14, 13, 12],
        "low":  [10, 9, 8, 5, 8, 9, 7, 8, 9],
    })


def test_buy_uses_last_confirmed_swing_low():
    result = calculate_m1_stop_loss(make_data(), "BUY")

    assert result["status"] == "STOP_LOSS_CONFIRMED"
    assert result["stop_loss"] == 7.0
    assert result["swing_index"] == 6


def test_sell_uses_last_confirmed_swing_high():
    result = calculate_m1_stop_loss(make_data(), "SELL")

    assert result["status"] == "STOP_LOSS_CONFIRMED"
    assert result["stop_loss"] == 14.0
    assert result["swing_index"] == 6


def test_buy_waits_without_confirmed_swing():
    data = pd.DataFrame({
        "high": [10, 11, 12, 13, 14],
        "low": [5, 6, 7, 8, 9],
    })

    result = calculate_m1_stop_loss(data, "BUY")

    assert result["status"] == "WAIT_FOR_CONFIRMED_SWING_LOW"
    assert result["stop_loss"] is None


def test_sell_waits_without_confirmed_swing():
    data = pd.DataFrame({
        "high": [10, 11, 12, 13, 14],
        "low": [5, 6, 7, 8, 9],
    })

    result = calculate_m1_stop_loss(data, "SELL")

    assert result["status"] == "WAIT_FOR_CONFIRMED_SWING_HIGH"
    assert result["stop_loss"] is None


def test_empty_data():
    data = pd.DataFrame(columns=["high", "low"])

    result = calculate_m1_stop_loss(data, "BUY")

    assert result["status"] == "WAIT_FOR_M1_DATA"


def test_invalid_direction():
    with pytest.raises(ValueError):
        calculate_m1_stop_loss(make_data(), "HOLD")


def test_missing_columns():
    data = pd.DataFrame({"close": [10, 11, 12]})

    with pytest.raises(ValueError):
        calculate_m1_stop_loss(data, "BUY")
