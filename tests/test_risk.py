import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from risk_agent import KellySizer, RiskMetrics, DrawdownCircuitBreaker, RegimeAdapter


class TestKellySizer:
    def setup_method(self):
        self.sizer = KellySizer(max_fraction=0.25, use_fractional=True, fractional_factor=0.5)

    def test_no_history(self):
        result = self.sizer.from_trade_history([])
        assert result["kelly_fraction"] == 0.1
        assert result["confidence"] == "low"

    def test_all_wins(self):
        history = [{"profit": 10}, {"profit": 5}, {"profit": 8}]
        result = self.sizer.from_trade_history(history)
        assert result["kelly_fraction"] <= 0.25
        assert result["win_rate"] == 1.0

    def test_all_losses(self):
        history = [{"profit": -5}, {"profit": -3}, {"profit": -10}]
        result = self.sizer.from_trade_history(history)
        assert result["kelly_fraction"] == 0.0

    def test_mixed_results(self):
        history = [{"profit": 10}, {"profit": -5}, {"profit": 8}, {"profit": -3}]
        result = self.sizer.from_trade_history(history)
        assert 0 <= result["kelly_fraction"] <= 0.25
        assert result["win_rate"] == 0.5


class TestRiskMetrics:
    def setup_method(self):
        self.metrics = RiskMetrics(confidence=0.95, lookback_days=30)

    def test_insufficient_data(self):
        result = self.metrics.var_cvar([0.01, 0.02])
        assert result["status"] == "insufficient_data"

    def test_var_cvar_normal(self):
        returns = [0.01, -0.02, 0.03, -0.01, 0.02, -0.03, 0.01, -0.02, 0.01, -0.01]
        result = self.metrics.var_cvar(returns)
        assert result["status"] == "ok"
        assert result["var_95"] > 0
        assert result["cvar_95"] > 0
        assert result["samples"] >= 10

    def test_daily_risk_limit(self):
        result = self.metrics.daily_risk_limit(100.0, 0.02)
        assert result["daily_var_amount"] == 2.0
        assert result["max_daily_loss"] == 2.0
        assert result["max_position_risk"] == 1.0


class TestDrawdownCircuitBreaker:
    def setup_method(self):
        self.breaker = DrawdownCircuitBreaker(halt_at=15.0, reduce_at=5.0, peak_balance=100.0)

    def test_normal_range(self):
        result = self.breaker.update(95.0)
        assert result["action"] == "REDUCE_SIZE"
        assert result["drawdown"] == 5.0

    def test_halt(self):
        result = self.breaker.update(84.0)
        assert result["action"] == "HALT_ALL_TRADING"
        assert result["drawdown"] == 16.0

    def test_full_recovery(self):
        result = self.breaker.update(110.0)
        assert result["action"] == "NORMAL"
        assert result["drawdown"] == 0.0

    def test_peak_update(self):
        self.breaker.update(120.0)
        assert self.breaker.peak_balance == 120.0


class TestRegimeAdapter:
    def setup_method(self):
        self.adapter = RegimeAdapter(lookback=5)

    def test_unknown_insufficient_data(self):
        regime = self.adapter.detect_regime([0.1, 0.2])
        assert regime == "ranging"

    def test_get_multiplier(self):
        assert self.adapter.get_multiplier("high_volatility") == 0.3
        assert self.adapter.get_multiplier("trending_up") == 1.2
        assert self.adapter.get_multiplier("ranging") == 0.5
        assert self.adapter.get_multiplier("unknown") == 0.5
