
import unittest

from engine.aura_position_manager import (
    Position,
    validate_structural_target,
    update_position,
)


class TestAuraPositionManager(unittest.TestCase):

    def create_buy(self):
        return Position(
            direction="BUY",
            entry=100,
            stop_loss=90,
            structural_target=130,
            initial_volume=1.0,
        )

    def create_sell(self):
        return Position(
            direction="SELL",
            entry=100,
            stop_loss=110,
            structural_target=70,
            initial_volume=1.0,
        )

    def test_initial_risk_is_preserved(self):
        position = self.create_buy()

        update_position(position, 110)

        self.assertEqual(position.initial_risk, 10)
        self.assertEqual(position.stop_loss, 100)

    def test_break_even_at_1r(self):
        position = self.create_buy()

        actions = update_position(position, 110)

        self.assertIn("MOVE_SL_TO_BE", actions)
        self.assertTrue(position.break_even_activated)

    def test_partial_close_at_2r(self):
        position = self.create_buy()

        actions = update_position(position, 120)

        self.assertIn("CLOSE_50_PERCENT", actions)
        self.assertEqual(position.remaining_volume, 0.5)
        self.assertTrue(position.partial_closed)

    def test_final_close_requires_both_targets(self):
        position = self.create_buy()

        update_position(position, 130)

        self.assertTrue(position.reached_3r)
        self.assertTrue(position.reached_structural_target)
        self.assertTrue(position.closed)
        self.assertEqual(position.remaining_volume, 0)

    def test_3r_before_structural_target(self):
        position = self.create_buy()
        position.structural_target = 150

        update_position(position, 130)

        self.assertTrue(position.reached_3r)
        self.assertFalse(position.reached_structural_target)
        self.assertFalse(position.closed)
        self.assertEqual(position.remaining_volume, 0.5)

        update_position(position, 150)

        self.assertTrue(position.reached_structural_target)
        self.assertTrue(position.closed)
        self.assertEqual(position.remaining_volume, 0)

    def test_structural_target_before_3r(self):
        position = self.create_buy()
        position.structural_target = 125

        update_position(position, 125)

        self.assertTrue(position.reached_structural_target)
        self.assertFalse(position.closed)

        update_position(position, 130)

        self.assertTrue(position.reached_3r)
        self.assertTrue(position.closed)

    def test_stop_loss_closes_position(self):
        position = self.create_buy()

        actions = update_position(position, 90)

        self.assertIn("CLOSE_POSITION_STOP_LOSS", actions)
        self.assertTrue(position.closed)

    def test_sell_break_even(self):
        position = self.create_sell()

        actions = update_position(position, 90)

        self.assertIn("MOVE_SL_TO_BE", actions)
        self.assertEqual(position.stop_loss, 100)

    def test_sell_partial_close(self):
        position = self.create_sell()

        actions = update_position(position, 80)

        self.assertIn("CLOSE_50_PERCENT", actions)
        self.assertEqual(position.remaining_volume, 0.5)

    def test_invalid_structural_target(self):
        position = self.create_buy()
        position.structural_target = 115

        self.assertFalse(
            validate_structural_target(position)
        )


if __name__ == "__main__":
    unittest.main()
