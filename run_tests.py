# AURA FLOW — Test Launcher

import unittest


if __name__ == "__main__":

    loader = unittest.TestLoader()

    suite = loader.discover(
        start_dir="tests",
        pattern="test_*.py"
    )

    runner = unittest.TextTestRunner(
        verbosity=2
    )

    result = runner.run(suite)

    if result.wasSuccessful():
        print("\nAURA FLOW: ALL TESTS PASSED")
    else:
        print("\nAURA FLOW: TESTS FAILED")
