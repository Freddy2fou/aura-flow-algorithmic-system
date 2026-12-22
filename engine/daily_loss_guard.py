"""Daily consecutive-stop protection for AURA FLOW backtests.

Naive market-data timestamps are interpreted as UTC, matching the Dukascopy
loader. Aware timestamps are converted to the configured trading timezone.
"""
import pandas as pd


class ConsecutiveLossGuard:
    def __init__(self, limit=3, timezone="America/New_York"):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        self.limit = limit
        self.timezone = timezone
        self.current_day = None
        self.consecutive_losses = 0
        self.blocked_days = set()
        self.blocked_trade_days = 0
        self.closed_sl = 0
        self.closed_tp = 0
        self.closed_be = 0

    def trading_day(self, timestamp):
        if timestamp is None:
            return None
        value = pd.Timestamp(timestamp)
        if value.tzinfo is None:
            value = value.tz_localize("UTC")
        return value.tz_convert(self.timezone).date().isoformat()

    def _roll_day(self, timestamp):
        day = self.trading_day(timestamp)
        if day is None:
            return None
        if day != self.current_day:
            self.current_day = day
            self.consecutive_losses = 0
        return day

    def is_blocked(self, timestamp):
        day = self._roll_day(timestamp)
        return day in self.blocked_days if day is not None else False

    def record_closed_trade(self, trade, timestamp):
        day = self._roll_day(timestamp)
        if day is None:
            return
        result = getattr(trade, "result", None)
        if result == "SL":
            self.closed_sl += 1
            self.consecutive_losses += 1
            if self.consecutive_losses >= self.limit:
                if day not in self.blocked_days:
                    self.blocked_days.add(day)
                    self.blocked_trade_days += 1
        elif result == "TP":
            self.closed_tp += 1
            self.consecutive_losses = 0
        elif result == "BE":
            self.closed_be += 1
            self.consecutive_losses = 0

    def summary(self):
        return {
            "daily_loss_limit": self.limit,
            "daily_loss_timezone": self.timezone,
            "daily_loss_blocked_days": self.blocked_trade_days,
            "daily_loss_closed_sl": self.closed_sl,
            "daily_loss_closed_tp": self.closed_tp,
            "daily_loss_closed_be": self.closed_be,
        }
