import unittest

import pandas as pd

from engine.market_structure import detect_market_structure
from engine.multi_timeframe import prepare_all_timeframes, prepare_timeframes_at


class TestPrecomputedTimeframeStructure(unittest.TestCase):
    def test_precomputed_h4_and_m15_structure_matches_closed_prefixes(self):
        times = pd.date_range("2025-01-01", periods=2400, freq="min")
        close = [100.0]
        for i in range(1, len(times)):
            close.append(close[-1] + (0.08 if (i // 17) % 2 == 0 else -0.06))
        close = pd.Series(close, dtype=float)
        data = pd.DataFrame({
            "time": times,
            "open": close.shift(1).fillna(close.iloc[0]),
            "high": close + 0.12,
            "low": close - 0.12,
            "close": close,
        })

        prepared = prepare_all_timeframes(data)
        for timeframe in ("H4", "M15"):
            full = prepared[timeframe]
            full_structured = prepared[f"{timeframe}_STRUCTURED"]
            self.assertEqual(len(full), len(full_structured))
            for end in sorted(set((min(4, len(full)), min(12, len(full)), len(full)))):
                if end <= 0:
                    continue
                expected = detect_market_structure(full.iloc[:end].reset_index(drop=True))
                actual = full_structured.iloc[:end].reset_index(drop=True)
                for column in ("bos", "mss", "structure"):
                    self.assertEqual(
                        expected[column].tolist(),
                        actual[column].tolist(),
                        f"{timeframe} {column} differs at closed prefix {end}",
                    )

    def test_timeframe_slices_include_precomputed_structure_columns(self):
        times = pd.date_range("2025-01-01", periods=2400, freq="min")
        close = pd.Series(100.0 + (pd.Series(range(len(times))) % 29) * 0.1)
        data = pd.DataFrame({
            "time": times,
            "open": close,
            "high": close + 0.1,
            "low": close - 0.1,
            "close": close,
        })
        prepared = prepare_all_timeframes(data)
        result = prepare_timeframes_at(
            data,
            pd.Timestamp("2025-01-02 15:59:00"),
            prepared_timeframes=prepared,
        )
        self.assertIn("bos", result["H4"].columns)
        self.assertIn("mss", result["H4"].columns)
        self.assertIn("bos", result["M15"].columns)
        self.assertIn("mss", result["M15"].columns)


if __name__ == "__main__":
    unittest.main()
