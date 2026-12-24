# AURA FLOW — Data Loader Tests V2

import unittest
import tempfile
import os
import pandas as pd

from engine.data_loader import load_market_data


class TestDataLoader(unittest.TestCase):

    def create_csv(self, data):
        folder = tempfile.TemporaryDirectory()
        path = os.path.join(folder.name, "market.csv")
        data.to_csv(path, index=False)
        return folder, path

    def test_load_valid_csv(self):
        data = pd.DataFrame({
            "time": ["2026-01-01 10:00", "2026-01-01 10:01"],
            "open": [100, 101],
            "high": [102, 103],
            "low": [99, 100],
            "close": [101, 102]
        })

        folder, path = self.create_csv(data)
        try:
            result = load_market_data(path)
            self.assertEqual(len(result), 2)
            self.assertTrue(
                pd.api.types.is_datetime64_any_dtype(result["time"])
            )
        finally:
            folder.cleanup()

    def test_sort_by_time(self):
        data = pd.DataFrame({
            "time": ["2026-01-01 10:02", "2026-01-01 10:01"],
            "open": [102, 101],
            "high": [103, 102],
            "low": [101, 100],
            "close": [102, 101]
        })

        folder, path = self.create_csv(data)
        try:
            result = load_market_data(path)
            self.assertTrue(result["time"].is_monotonic_increasing)
        finally:
            folder.cleanup()

    def test_remove_duplicate_times(self):
        data = pd.DataFrame({
            "time": ["2026-01-01 10:00", "2026-01-01 10:00"],
            "open": [100, 101],
            "high": [102, 103],
            "low": [99, 100],
            "close": [101, 102]
        })

        folder, path = self.create_csv(data)
        try:
            result = load_market_data(path)
            self.assertEqual(len(result), 1)
        finally:
            folder.cleanup()

    def test_invalid_candles_raise_error_when_no_data_remains(self):
        data = pd.DataFrame({
            "time": ["2026-01-01 10:00"],
            "open": [100],
            "high": [98],
            "low": [99],
            "close": [101]
        })

        folder, path = self.create_csv(data)
        try:
            with self.assertRaisesRegex(
                ValueError,
                "Aucune bougie OHLC exploitable"
            ):
                load_market_data(path)
        finally:
            folder.cleanup()

    def test_missing_column_raises_error(self):
        data = pd.DataFrame({
            "time": ["2026-01-01 10:00"],
            "open": [100],
            "high": [102],
            "low": [99]
        })

        folder, path = self.create_csv(data)
        try:
            with self.assertRaises(ValueError):
                load_market_data(path)
        finally:
            folder.cleanup()

    def test_load_mt5_tab_separated_export(self):
        content = (
            "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t"
            "<CLOSE>\t<TICKVOL>\n"
            "2026.01.01\t10:00:00\t100.0\t102.0\t"
            "99.0\t101.0\t250\n"
            "2026.01.01\t10:01:00\t101.0\t103.0\t"
            "100.0\t102.0\t300\n"
        )

        folder = tempfile.TemporaryDirectory()
        path = os.path.join(folder.name, "mt5_export.csv")

        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(content)

            result = load_market_data(path)

            self.assertEqual(len(result), 2)
            self.assertEqual(result.iloc[0]["open"], 100.0)
            self.assertEqual(result.iloc[1]["close"], 102.0)
            self.assertEqual(result.iloc[0]["tick_volume"], 250)
            self.assertTrue(
                pd.api.types.is_datetime64_any_dtype(result["time"])
            )
        finally:
            folder.cleanup()

    def test_load_mt5_export_preserves_historical_spread_column(self):
        content = (
            "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t"
            "<CLOSE>\t<TICKVOL>\t<SPREAD>\n"
            "2026.01.01\t10:00:00\t100.0\t102.0\t"
            "99.0\t101.0\t250\t18\n"
            "2026.01.01\t10:01:00\t101.0\t103.0\t"
            "100.0\t102.0\t300\t22\n"
        )

        folder = tempfile.TemporaryDirectory()
        path = os.path.join(folder.name, "mt5_spread_export.csv")

        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(content)

            result = load_market_data(path)

            self.assertIn("spread", result.columns)
            self.assertEqual(result["spread"].tolist(), [18, 22])
        finally:
            folder.cleanup()

    def test_optional_cleaning_report_counts_removed_rows(self):
        data = pd.DataFrame({
            "time": [
                "2026-01-01 10:00", "2026-01-01 10:00",
                "2026-01-01 10:02", "2026-01-01 10:03",
                "2026-01-01 10:04"
            ],
            "open": [100, 101, float("inf"), 0, 100],
            "high": [102, 103, 105, 2, 98],
            "low": [99, 100, 99, 0, 99],
            "close": [101, 102, 101, 1, 101]
        })

        folder, path = self.create_csv(data)
        try:
            result, report = load_market_data(path, return_report=True)
            self.assertEqual(len(result), 1)
            self.assertEqual(report["rows_read"], 5)
            self.assertEqual(report["rows_non_finite_ohlc"], 1)
            self.assertEqual(report["rows_non_positive_ohlc"], 1)
            self.assertEqual(report["rows_incoherent_ohlc"], 1)
            self.assertEqual(report["duplicate_timestamp_rows"], 1)
            self.assertEqual(report["rows_loaded"], 1)
            self.assertEqual(report["rows_removed_total"], 4)
        finally:
            folder.cleanup()

    def test_default_loader_return_type_is_unchanged(self):
        data = pd.DataFrame({
            "time": ["2026-01-01 10:00"],
            "open": [100], "high": [102], "low": [99], "close": [101]
        })
        folder, path = self.create_csv(data)
        try:
            result = load_market_data(path)
            self.assertIsInstance(result, pd.DataFrame)
        finally:
            folder.cleanup()


if __name__ == "__main__":
    unittest.main()
