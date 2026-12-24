import os
import tempfile
import unittest

import pandas as pd

from engine.data_loader import load_market_data


class TestDukascopyCsv(unittest.TestCase):
    def test_loads_epoch_millisecond_timestamp_csv(self):
        content = (
            "timestamp,open,high,low,close,volume\n"
            "1577836800000,1515.0,1516.0,1514.0,1515.5,12.5\n"
            "1577836860000,1515.5,1517.0,1515.0,1516.5,13.0\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "dukascopy.csv")
            with open(path, "w", encoding="utf-8") as file:
                file.write(content)

            result = load_market_data(path)

        self.assertEqual(len(result), 2)
        self.assertEqual(result.iloc[0]["time"], pd.Timestamp("2020-01-01 00:00:00"))
        self.assertEqual(result.iloc[1]["time"], pd.Timestamp("2020-01-01 00:01:00"))
        self.assertEqual(result.iloc[0]["open"], 1515.0)
        self.assertEqual(result.iloc[1]["close"], 1516.5)


if __name__ == "__main__":
    unittest.main()
