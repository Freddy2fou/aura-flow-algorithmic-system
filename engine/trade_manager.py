
# AURA FLOW — Trade Manager V5

from dataclasses import dataclass
from datetime import datetime
from math import isfinite


@dataclass
class SimulatedTrade:
    direction: str
    entry: float
    stop_loss: float
    structural_target: float

    status: str = "OPEN"
    exit_price: float = 0.0
    result: str = "PENDING"
    exit_reason: str = ""
    entry_time: str = None
    entry_timing: str = None
    exit_time: str = None

    initial_risk: float = 0.0
    remaining_volume: float = 1.0
    realized_r: float = 0.0
    balance_before: float = 0.0
    risk_amount: float = 0.0
    lots: float = None
    account_currency: str = "USD"
    realized_cash: float = 0.0
    execution_costs: float = 0.0
    partial_exit_price: float = None
    partial_exit_time: str = None
    balance_after: float = None

    break_even_activated: bool = False
    partial_closed: bool = False
    reached_3r: bool = False
    reached_structural_target: bool = False

    h4_bias: str = None
    m15_direction: str = None
    scenario: str = None
    price_in_h4_zone: bool = None
    m15_sweep: str = None
    scenario_attribution: str = None
    setup_path: str = None
    m3_wedge_type: str = None
    h4_retest_source: str = None
    h4_retest_level: float = None
    m15_retest_level: float = None
    final_target_r: float = None
    m3_upper_slope: float = None
    m3_lower_slope: float = None
    m3_wedge_width_now: float = None
    m3_wedge_width_start: float = None
    m3_wedge_width_ratio: float = None
    m3_wedge_age_bars: int = None
    m3_apex_distance_bars: float = None
    m3_breakout_distance: float = None
    m3_breakout_width_fraction: float = None
    m3_pivot_high_count: int = None
    m3_pivot_low_count: int = None
    m3_stop_distance_price: float = None


def _duration_minutes(entry_time, exit_time):
    """Retourne la durée en minutes; None si les dates sont absentes ou invalides."""
    if not entry_time or not exit_time:
        return None
    try:
        start = datetime.fromisoformat(str(entry_time))
        end = datetime.fromisoformat(str(exit_time))
        seconds = (end - start).total_seconds()
    except (TypeError, ValueError, OverflowError):
        return None
    if not isfinite(seconds) or seconds < 0:
        return None
    return round(seconds / 60, 2)


class TradeManager:

    def __init__(
        self, initial_balance=1000.0, risk_percent=1.0,
        max_simultaneous_trades=1, minimum_structural_rr=2.0,
        break_even_at_r=1.0, partial_close_at_r=2.0,
        partial_close_percent=50.0, final_target_r=3.0,
        commission_per_lot_per_side=0.0
    ):
        try:
            initial_balance = float(initial_balance)
            risk_percent = float(risk_percent)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Invalid balance or risk percent")

        if not isfinite(initial_balance) or initial_balance <= 0:
            raise ValueError("Invalid initial balance")
        if not isfinite(risk_percent) or not 0 < risk_percent <= 100:
            raise ValueError("Invalid risk percent")

        self.initial_balance = initial_balance
        self.balance = initial_balance
        if (
            isinstance(max_simultaneous_trades, bool)
            or not isinstance(max_simultaneous_trades, int)
            or max_simultaneous_trades < 1
        ):
            raise ValueError("Invalid maximum simultaneous trades")

        numeric_settings = {
            "minimum_structural_rr": minimum_structural_rr,
            "break_even_at_r": break_even_at_r,
            "partial_close_at_r": partial_close_at_r,
            "partial_close_percent": partial_close_percent,
            "final_target_r": final_target_r,
        }
        try:
            numeric_settings = {
                name: float(value) for name, value in numeric_settings.items()
            }
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Invalid trade management settings")

        if not all(isfinite(value) for value in numeric_settings.values()):
            raise ValueError("Trade management settings must be finite")
        if numeric_settings["minimum_structural_rr"] < 2:
            raise ValueError("Minimum structural RR must be at least 2")
        if numeric_settings["break_even_at_r"] <= 0:
            raise ValueError("Break-even threshold must be positive")
        if numeric_settings["partial_close_at_r"] <= numeric_settings["break_even_at_r"]:
            raise ValueError("Partial close must follow break-even")
        if not 0 < numeric_settings["partial_close_percent"] < 100:
            raise ValueError("Partial close percent must be between 0 and 100")
        if numeric_settings["final_target_r"] <= numeric_settings["partial_close_at_r"]:
            raise ValueError("Final target must follow partial close")

        self.risk_percent = risk_percent
        self.max_simultaneous_trades = max_simultaneous_trades
        self.minimum_structural_rr = numeric_settings["minimum_structural_rr"]
        self.break_even_at_r = numeric_settings["break_even_at_r"]
        self.partial_close_at_r = numeric_settings["partial_close_at_r"]
        self.partial_close_percent = numeric_settings["partial_close_percent"]
        self.final_target_r = numeric_settings["final_target_r"]
        try:
            commission_per_lot_per_side = float(commission_per_lot_per_side)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Invalid commission per lot per side")
        if not isfinite(commission_per_lot_per_side) or commission_per_lot_per_side < 0:
            raise ValueError("Invalid commission per lot per side")
        self.commission_per_lot_per_side = commission_per_lot_per_side
        self.trades = []

    def _ensure_owned_trade(self, trade):
        if not any(existing is trade for existing in self.trades):
            raise ValueError("Trade does not belong to this manager")

    def open_trade(
        self, direction, entry, stop_loss, structural_target,
        entry_time=None, diagnostics=None, risk_amount_override=None,
        lots=None, entry_timing=None
    ):
        if direction not in ("BUY", "SELL"):
            raise ValueError("Invalid direction")
        if diagnostics is not None and not isinstance(diagnostics, dict):
            raise ValueError("Diagnostics must be a dictionary or None")

        try:
            entry = float(entry)
            stop_loss = float(stop_loss)
            structural_target = float(structural_target)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Trade prices must be finite numbers")

        if not all(isfinite(value) for value in (
            entry, stop_loss, structural_target
        )):
            raise ValueError("Trade prices must be finite numbers")

        risk = abs(entry - stop_loss)
        reward = abs(structural_target - entry)

        if not isfinite(risk) or risk <= 0:
            raise ValueError("Invalid stop loss")
        if not isfinite(reward):
            raise ValueError("Invalid structural target")

        if direction == "BUY":
            if not stop_loss < entry < structural_target:
                raise ValueError("Invalid BUY levels")
        else:
            if not structural_target < entry < stop_loss:
                raise ValueError("Invalid SELL levels")

        if reward < self.minimum_structural_rr * risk:
            raise ValueError("Structural target below 2R")

        if not isfinite(self.balance) or self.balance <= 0:
            raise ValueError("Insufficient balance to open a new trade")

        open_count = sum(t.status == "OPEN" for t in self.trades)
        if open_count >= self.max_simultaneous_trades:
            raise ValueError("Maximum simultaneous trades reached")

        if risk_amount_override is None:
            risk_amount = self.balance * (self.risk_percent / 100.0)
        else:
            try:
                risk_amount = float(risk_amount_override)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("Invalid monetary risk amount")
        if not isfinite(risk_amount) or risk_amount <= 0:
            raise ValueError("Invalid monetary risk amount")
        if risk_amount > self.balance:
            raise ValueError("monetary risk cannot exceed account balance")

        if lots is not None:
            try:
                lots = float(lots)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("Invalid trade volume")
            if not isfinite(lots) or lots <= 0:
                raise ValueError("Invalid trade volume")
        if self.commission_per_lot_per_side > 0 and lots is None:
            raise ValueError("Lots are required when commission is enabled")

        trade = SimulatedTrade(
            direction=direction,
            entry=entry,
            stop_loss=stop_loss,
            structural_target=structural_target,
            entry_time=entry_time,
            entry_timing=entry_timing,
            initial_risk=risk,
            balance_before=self.balance,
            risk_amount=risk_amount,
            lots=lots,
            h4_bias=(diagnostics or {}).get("h4_bias"),
            m15_direction=(diagnostics or {}).get("m15_direction"),
            scenario=(diagnostics or {}).get("scenario") or (diagnostics or {}).get("path"),
            price_in_h4_zone=(diagnostics or {}).get("price_in_h4_zone"),
            m15_sweep=(diagnostics or {}).get("m15_sweep"),
            scenario_attribution=",".join((diagnostics or {}).get("confirmed_scenarios", []))
                or (diagnostics or {}).get("scenario_attribution")
                or (diagnostics or {}).get("scenario")
                or (diagnostics or {}).get("path"),
            setup_path=(diagnostics or {}).get("path"),
            m3_wedge_type=(diagnostics or {}).get("m3_wedge_type"),
            h4_retest_source=(diagnostics or {}).get("h4_retest_source"),
            h4_retest_level=(diagnostics or {}).get("h4_retest_level"),
            m15_retest_level=(diagnostics or {}).get("m15_retest_level"),
            final_target_r=(diagnostics or {}).get("final_target_r"),
            m3_upper_slope=(diagnostics or {}).get("m3_upper_slope"),
            m3_lower_slope=(diagnostics or {}).get("m3_lower_slope"),
            m3_wedge_width_now=(diagnostics or {}).get("m3_wedge_width_now"),
            m3_wedge_width_start=(diagnostics or {}).get("m3_wedge_width_start"),
            m3_wedge_width_ratio=(diagnostics or {}).get("m3_wedge_width_ratio"),
            m3_wedge_age_bars=(diagnostics or {}).get("m3_wedge_age_bars"),
            m3_apex_distance_bars=(diagnostics or {}).get("m3_apex_distance_bars"),
            m3_breakout_distance=(diagnostics or {}).get("m3_breakout_distance"),
            m3_breakout_width_fraction=(diagnostics or {}).get("m3_breakout_width_fraction"),
            m3_pivot_high_count=(diagnostics or {}).get("m3_pivot_high_count"),
            m3_pivot_low_count=(diagnostics or {}).get("m3_pivot_low_count"),
            m3_stop_distance_price=(diagnostics or {}).get("m3_stop_distance_price"),
        )

        self.trades.append(trade)
        self._charge_commission(trade, 1.0)
        trade.balance_after = self.balance
        return trade

    def _charge_commission(self, trade, volume_fraction):
        if self.commission_per_lot_per_side <= 0:
            return 0.0
        if trade.lots is None:
            raise ValueError("Lots are required when commission is enabled")
        cost = (
            self.commission_per_lot_per_side
            * trade.lots
            * float(volume_fraction)
        )
        if not isfinite(cost) or cost < 0:
            raise ValueError("Invalid execution commission")
        trade.execution_costs += cost
        self.balance -= cost
        return cost

    def close_trade(self, trade, price, result, exit_reason=None, exit_time=None):
        self._ensure_owned_trade(trade)
        if trade.status != "OPEN":
            return trade

        try:
            price = float(price)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Exit price must be finite")

        if not isfinite(price):
            raise ValueError("Exit price must be finite")

        exit_r = (
            (price - trade.entry) / trade.initial_risk
            if trade.direction == "BUY"
            else (trade.entry - price) / trade.initial_risk
        )

        closing_volume = trade.remaining_volume
        closing_r = closing_volume * exit_r
        closing_cash = closing_r * trade.risk_amount
        if not isfinite(closing_r) or not isfinite(closing_cash):
            raise ValueError("Trade result is not finite")

        trade.realized_r += closing_r
        trade.remaining_volume = 0
        trade.exit_price = price
        trade.exit_reason = exit_reason or result
        if exit_time is not None:
            trade.exit_time = str(exit_time)
        trade.status = "CLOSED"
        trade.result = (
            "TP" if trade.realized_r > 0
            else "SL" if trade.realized_r < 0
            else "BE"
        )
        trade.realized_cash += closing_cash
        self.balance += closing_cash
        self._charge_commission(trade, closing_volume)
        trade.balance_after = self.balance
        return trade

    def update_trade(self, trade, candle):

        self._ensure_owned_trade(trade)
        if trade.status != "OPEN":
            return trade

        try:
            high = float(candle["high"])
            low = float(candle["low"])
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError("Candle high/low must be finite numbers")

        if not isfinite(high) or not isfinite(low) or high < low:
            raise ValueError("Invalid candle range")

        buy = trade.direction == "BUY"

        # Si l'ouverture traverse le stop, l'exécution se fait au prix
        # d'ouverture disponible, pas au stop théorique (slippage de gap).
        opening_price = None
        if "open" in candle:
            try:
                opening_price = float(candle["open"])
            except (TypeError, ValueError, OverflowError):
                raise ValueError("Candle open must be a finite number")
            if not isfinite(opening_price) or not low <= opening_price <= high:
                raise ValueError("Invalid candle open")

        stop_crossed_at_open = (
            opening_price is not None
            and (
                opening_price <= trade.stop_loss
                if buy else opening_price >= trade.stop_loss
            )
        )
        if stop_crossed_at_open:
            return self.close_trade(
                trade,
                opening_price,
                "SL",
                exit_reason="GAP_STOP",
                exit_time=candle.get("time")
            )

        # Mémoriser les objectifs déjà atteints avant cette bougie.
        had_3r = trade.reached_3r
        had_structural_target = trade.reached_structural_target

        # 2. Niveaux calculés sur le risque initial
        one_r = trade.entry + (
            self.break_even_at_r * trade.initial_risk
            if buy else -self.break_even_at_r * trade.initial_risk
        )
        two_r = trade.entry + (
            self.partial_close_at_r * trade.initial_risk
            if buy else -self.partial_close_at_r * trade.initial_risk
        )
        three_r = trade.entry + (
            self.final_target_r * trade.initial_risk
            if buy else -self.final_target_r * trade.initial_risk
        )

        # Les ordres déjà franchis par le prix d'ouverture doivent être
        # exécutés avant d'analyser un éventuel retour intrabougie.
        opening_crossed_two = (
            opening_price is not None
            and (opening_price >= two_r if buy else opening_price <= two_r)
        )
        opening_crossed_three_and_structural = (
            opening_price is not None
            and (
                opening_price >= max(three_r, trade.structural_target)
                if buy
                else opening_price <= min(three_r, trade.structural_target)
            )
        )
        if opening_crossed_two and not trade.partial_closed:
            partial_fraction = self.partial_close_percent / 100.0
            partial_r = (
                (opening_price - trade.entry) / trade.initial_risk
                if buy else (trade.entry - opening_price) / trade.initial_risk
            ) * partial_fraction
            trade.realized_r += partial_r
            partial_cash = partial_r * trade.risk_amount
            trade.realized_cash += partial_cash
            self.balance += partial_cash
            self._charge_commission(trade, partial_fraction)
            trade.partial_exit_price = opening_price
            trade.partial_exit_time = candle.get("time")
            trade.balance_after = self.balance
            trade.remaining_volume = 1.0 - partial_fraction
            trade.partial_closed = True
            trade.break_even_activated = True
            trade.stop_loss = trade.entry
        if opening_crossed_three_and_structural:
            trade.reached_3r = True
            trade.reached_structural_target = True
            return self.close_trade(
                trade, opening_price, "TP", exit_time=candle.get("time")
            )

        # L'ouverture est le premier prix connu de la bougie. Si elle a
        # déjà atteint 1R, le stop est déplacé à BE avant d'examiner le
        # chemin intrabougie (high/low) de cette même bougie.
        opening_crossed_one = (
            opening_price is not None
            and (opening_price >= one_r if buy else opening_price <= one_r)
        )
        if opening_crossed_one and not trade.break_even_activated:
            trade.break_even_activated = True
            trade.stop_loss = trade.entry

        # Après traitement des ordres déclenchés à l'ouverture, vérifier
        # le stop avec le niveau désormais actif. Cela évite qu'un gap
        # favorable suivi d'un retracement soit compté comme une position
        # encore ouverte ou comme un stop initial.
        stop_hit = (
            low <= trade.stop_loss
            if buy else high >= trade.stop_loss
        )
        if stop_hit:
            fill_price = trade.stop_loss
            stop_event = (
                "BE" if fill_price == trade.entry
                else "TP" if ((fill_price > trade.entry) if buy else (fill_price < trade.entry))
                else "SL"
            )
            return self.close_trade(
                trade, fill_price, stop_event,
                exit_time=candle.get("time")
            )

        reached_one = high >= one_r if buy else low <= one_r

        # 3. Nouveau break-even et retour à l'entrée
        if reached_one and not trade.break_even_activated:

            returned_to_entry = (
                low <= trade.entry
                if buy else high >= trade.entry
            )

            trade.break_even_activated = True
            trade.stop_loss = trade.entry

            if returned_to_entry:
                return self.close_trade(
                    trade, trade.entry, "BE",
                    exit_time=candle.get("time")
                )

        # 4. Prise partielle à +2R
        reached_two = high >= two_r if buy else low <= two_r

        if reached_two and not trade.partial_closed:
            partial_fraction = self.partial_close_percent / 100.0
            partial_fill = two_r
            if opening_price is not None:
                if buy and opening_price >= two_r:
                    partial_fill = opening_price
                elif not buy and opening_price <= two_r:
                    partial_fill = opening_price
            partial_exit_r = (
                (partial_fill - trade.entry) / trade.initial_risk
                if buy else (trade.entry - partial_fill) / trade.initial_risk
            )
            partial_r = partial_exit_r * partial_fraction
            trade.realized_r += partial_r
            partial_cash = partial_r * trade.risk_amount
            trade.realized_cash += partial_cash
            self.balance += partial_cash
            self._charge_commission(trade, partial_fraction)
            trade.partial_exit_price = partial_fill
            if candle.get("time") is not None:
                trade.partial_exit_time = str(candle.get("time"))
            trade.balance_after = self.balance
            trade.remaining_volume = 1.0 - partial_fraction
            trade.partial_closed = True

        # 5. Mémorisation des deux objectifs
        if (high >= three_r if buy else low <= three_r):
            trade.reached_3r = True

        target_hit = (
            high >= trade.structural_target
            if buy else low <= trade.structural_target
        )

        if target_hit:
            trade.reached_structural_target = True

        # 6. Fermeture seulement si les deux objectifs sont atteints
        if (
            trade.reached_3r
            and trade.reached_structural_target
        ):
            if had_3r and not had_structural_target:
                final_price = trade.structural_target
            elif had_structural_target and not had_3r:
                final_price = three_r
            else:
                # Si l'ouverture traverse les deux objectifs, les deux ordres
                # limites bénéficient du même prix disponible à l'ouverture.
                # Sinon, l'ordre intrabougie reste inconnu : choix conservateur.
                opening_crossed_both = (
                    opening_price is not None
                    and (
                        opening_price >= max(three_r, trade.structural_target)
                        if buy
                        else opening_price <= min(three_r, trade.structural_target)
                    )
                )
                if opening_crossed_both:
                    final_price = opening_price
                else:
                    final_price = (
                        min(three_r, trade.structural_target)
                        if buy else max(three_r, trade.structural_target)
                    )

            return self.close_trade(
                trade, final_price, "TP",
                exit_time=candle.get("time")
            )

        return trade

    def get_summary(self):

        closed = [
            t for t in self.trades
            if t.status == "CLOSED"
        ]

        wins = sum(t.realized_r > 0 for t in closed)
        losses = sum(t.realized_r < 0 for t in closed)
        breakeven = sum(
            t.result == "BE" for t in closed
        )

        closed_count = len(closed)
        total_r = sum(t.realized_r for t in self.trades)
        closed_r = sum(t.realized_r for t in closed)

        win_rate = (
            round(wins / closed_count * 100, 2)
            if closed_count else 0.0
        )

        average_r = (
            round(closed_r / closed_count, 2)
            if closed_count else 0.0
        )

        trade_ledger = [
            {
                "trade_number": number,
                "entry_time": trade.entry_time,
                "entry_timing": trade.entry_timing,
                "exit_time": trade.exit_time,
                "duration_minutes": _duration_minutes(
                    trade.entry_time, trade.exit_time
                ),
                "direction": trade.direction,
                "h4_bias": trade.h4_bias,
                "m15_direction": trade.m15_direction,
                "scenario": trade.scenario,
                "scenario_attribution": trade.scenario_attribution,
                "setup_path": trade.setup_path,
                "m3_wedge_type": trade.m3_wedge_type,
                "h4_retest_source": trade.h4_retest_source,
                "h4_retest_level": trade.h4_retest_level,
                "m15_retest_level": trade.m15_retest_level,
                "final_target_r": trade.final_target_r,
                "m3_upper_slope": trade.m3_upper_slope,
                "m3_lower_slope": trade.m3_lower_slope,
                "m3_wedge_width_now": trade.m3_wedge_width_now,
                "m3_wedge_width_start": trade.m3_wedge_width_start,
                "m3_wedge_width_ratio": trade.m3_wedge_width_ratio,
                "m3_wedge_age_bars": trade.m3_wedge_age_bars,
                "m3_apex_distance_bars": trade.m3_apex_distance_bars,
                "m3_breakout_distance": trade.m3_breakout_distance,
                "m3_breakout_width_fraction": trade.m3_breakout_width_fraction,
                "m3_pivot_high_count": trade.m3_pivot_high_count,
                "m3_pivot_low_count": trade.m3_pivot_low_count,
                "m3_stop_distance_price": trade.m3_stop_distance_price,
                "price_in_h4_zone": trade.price_in_h4_zone,
                "m15_sweep": trade.m15_sweep,
                "entry": trade.entry,
                "stop_loss_initial": (
                    trade.entry + trade.initial_risk
                    if trade.direction == "SELL"
                    else trade.entry - trade.initial_risk
                ),
                "structural_target": trade.structural_target,
                "exit_price": trade.exit_price if trade.status == "CLOSED" else None,
                "status": trade.status,
                "result": trade.result,
                "exit_reason": trade.exit_reason or None,
                "realized_r": round(trade.realized_r, 4),
                "balance_before": round(trade.balance_before, 2),
                "risk_amount": round(trade.risk_amount, 2),
                "lots": trade.lots,
                "account_currency": trade.account_currency,
                "realized_cash": round(trade.realized_cash, 2),
                "execution_costs": round(trade.execution_costs, 2),
                "net_realized_cash": round(trade.realized_cash - trade.execution_costs, 2),
                "remaining_volume": trade.remaining_volume,
                "partial_exit_price": trade.partial_exit_price,
                "partial_exit_time": trade.partial_exit_time,
                "balance_after": (
                    round(trade.balance_after, 2)
                    if trade.balance_after is not None else None
                ),
                "partial_closed": trade.partial_closed,
                "break_even_activated": trade.break_even_activated,
                "reached_3r": trade.reached_3r,
                "reached_structural_target": trade.reached_structural_target
            }
            for number, trade in enumerate(self.trades, start=1)
        ]

        return {
            "trades": trade_ledger,
            "total_trades": len(self.trades),
            "closed_trades": closed_count,
            "wins": wins,
            "losses": losses,
            "breakeven": breakeven,
            "open_trades": sum(
                t.status == "OPEN" for t in self.trades
            ),
            "gap_exits": sum(
                t.exit_reason in ("GAP_EXIT", "GAP_STOP") for t in closed
            ),
            "pre_gap_exits": sum(
                t.exit_reason == "PRE_GAP_EXIT" for t in closed
            ),
            "ledger_realized_cash": round(
                sum(t.realized_cash for t in self.trades), 2
            ),
            "total_execution_costs": round(
                sum(t.execution_costs for t in self.trades), 2
            ),
            "ledger_net_realized_cash": round(
                sum(t.realized_cash - t.execution_costs for t in self.trades), 2
            ),
            "cash_reconciliation_difference": round(
                self.balance - (
                    self.initial_balance
                    + sum(t.realized_cash - t.execution_costs for t in self.trades)
                ),
                8
            ),
            "cash_reconciliation_ok": abs(
                self.balance - (
                    self.initial_balance
                    + sum(t.realized_cash - t.execution_costs for t in self.trades)
                )
            ) < 1e-7,
            "win_rate": win_rate,
            "total_r": round(total_r, 2),
            "average_r": average_r,
            "initial_balance": round(self.initial_balance, 2),
            "final_balance": round(self.balance, 2),
            "net_profit": round(self.balance - self.initial_balance, 2),
            "return_percent": round(
                (self.balance - self.initial_balance)
                / self.initial_balance * 100,
                2
            ),
            "risk_percent": self.risk_percent
        }
