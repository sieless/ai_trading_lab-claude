import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    quantize_lot_size, ALLOWED_LOT_STEPS, MAX_OPEN_TRADES,
    SCALP_PROFIT_CLOSE_USD, SCALP_MANAGEMENT_INTERVAL_SEC,
    ACCOUNT_BALANCE, DRAWDOWN_HALT_PERCENT, DRAWDOWN_REDUCE_PERCENT,
    CONSECUTIVE_LOSS_HALT, MAX_RISK_PERCENT, STARTING_BALANCE,
    KELLY_MAX_FRACTION
)


class TestQuantizeLotSize:
    def test_minimum_lot(self):
        assert quantize_lot_size(0.001) == 0.01
        assert quantize_lot_size(0.005) == 0.01
        assert quantize_lot_size(0.0) == 0.01
        assert quantize_lot_size(-0.01) == 0.01

    def test_standard_lots(self):
        assert quantize_lot_size(0.01) == 0.01
        assert quantize_lot_size(0.02) == 0.02
        assert quantize_lot_size(0.05) == 0.05
        assert quantize_lot_size(0.10) == 0.10

    def test_flooring(self):
        assert quantize_lot_size(0.011) == 0.02
        assert quantize_lot_size(0.023) == 0.03
        assert quantize_lot_size(0.07) == 0.07

    def test_max_lot(self):
        assert quantize_lot_size(2.0) == ALLOWED_LOT_STEPS[-1]

    def test_allowed_steps_sorted(self):
        assert ALLOWED_LOT_STEPS == sorted(ALLOWED_LOT_STEPS)


class TestConfigValues:
    def test_max_open_trades(self):
        assert MAX_OPEN_TRADES == 10

    def test_scalp_profit_exit(self):
        assert SCALP_PROFIT_CLOSE_USD == 0.50
        assert SCALP_MANAGEMENT_INTERVAL_SEC <= 0.25

    def test_account_balance(self):
        assert ACCOUNT_BALANCE == 10
        assert STARTING_BALANCE == 10

    def test_drawdown_limits(self):
        assert DRAWDOWN_HALT_PERCENT == 8.0
        assert DRAWDOWN_REDUCE_PERCENT == 4.0

    def test_consecutive_loss_halt(self):
        assert CONSECUTIVE_LOSS_HALT == 3

    def test_max_risk_percent(self):
        assert MAX_RISK_PERCENT == 1.0

    def test_kelly_fraction(self):
        assert KELLY_MAX_FRACTION == 0.25
