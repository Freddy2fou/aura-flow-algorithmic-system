
import unittest
import tempfile
import os
import pandas as pd

from engine.data_loader import load_market_data


class TestHistDataLoader(unittest.TestCase):

    def test_load_headerless_histdata_csv(self):
        content = (
            "2025.01.02,10:00,2650.100000,2651.200000,"
            "2649.900000,2650.800000,0\n"
            "2025.01.02,10:01,2650.800000,2652.000000,"
            "2650.500000,2651.700000,0\n"
        )

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "histdata.csv")

            with open(path, "w", encoding="utf-8") as file:
                file.write(content)

            result = load_market_data(path)

        self.assertEqual(len(result), 2)
        self.assertEqual(result.iloc[0]["open"], 2650.1)
        self.assertEqual(result.iloc[1]["close"], 2651.7)
        self.assertEqual(
            result.iloc[0]["time"],
            pd.Timestamp("2025-01-02 10:00")
        )
        self.assertTrue(
            pd.api.types.is_datetime64_any_dtype(result["time"])
        )
        self.assertTrue(result["time"].is_monotonic_increasing)


if __name__ == "__main__":
    unittest.main()
