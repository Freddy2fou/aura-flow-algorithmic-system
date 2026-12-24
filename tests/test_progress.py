import os
import tempfile
import unittest
from unittest.mock import patch

from engine.progress import report_progress


class TestProgressReporting(unittest.TestCase):

    def test_progress_is_appended_to_configured_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "progress.log")
            with patch.dict(os.environ, {"AURA_FLOW_PROGRESS_PATH": path}):
                report_progress("étape de test")
                report_progress("deuxième étape")

            with open(path, encoding="utf-8") as progress_file:
                self.assertEqual(
                    progress_file.read(),
                    "étape de test\ndeuxième étape\n"
                )


if __name__ == "__main__":
    unittest.main()
