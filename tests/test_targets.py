
import pandas as pd
import pytest

from engine.targets import identify_structural_target


def sample_data():
    return pd.DataFrame({
        "high": [10, 12, 15, 13, 11, 10, 9],
        "low": [8, 7, 6, 5, 6, 7, 8]
    })


def test_bullish_target_is_last_confirmed_swing_high():
    result = identify_structural_target(
        sample_data(),
        "BULLISH"
    )

    assert result["target"] == 15
    assert result["target_type"] == "HIGH"
    assert result["status"] == "STRUCTURAL_TARGET_CONFIRMED"


def test_bearish_target_is_last_confirmed_swing_low():
    result = identify_structural_target(
        sample_data(),
        "BEARISH"
    )

    assert result["target"] == 5
    assert result["target_type"] == "LOW"
    assert result["status"] == "STRUCTURAL_TARGET_CONFIRMED"


def test_waits_when_no_confirmed_swing_exists():
    data = pd.DataFrame({
        "high": [10, 11, 12],
        "low": [8, 7, 6]
    })

    result = identify_structural_target(data, "BULLISH")

    assert result["target"] is None
    assert result["status"] == "WAIT_FOR_STRUCTURAL_TARGET"


def test_empty_data_returns_wait_status():
    data = pd.DataFrame(columns=["high", "low"])

    result = identify_structural_target(data, "BULLISH")

    assert result["target"] is None
    assert result["status"] == "WAIT_FOR_STRUCTURAL_TARGET"


def test_invalid_direction_is_rejected():
    with pytest.raises(ValueError):
        identify_structural_target(sample_data(), "SIDEWAYS")


def test_missing_columns_are_rejected():
    data = pd.DataFrame({"close": [10, 11, 12]})

    with pytest.raises(ValueError):
        identify_structural_target(data, "BULLISH")


def test_invalid_lookback_is_rejected():
    with pytest.raises(ValueError):
        identify_structural_target(
            sample_data(),
            "BULLISH",
            swing_lookback=0
        )
