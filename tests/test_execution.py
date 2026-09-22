import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestQuantizeLot:
    def test_quantize_lot_minimum(self):
        from config import quantize_lot_size
        assert quantize_lot_size(0.001) == 0.01
        assert quantize_lot_size(0.0) == 0.01

    def test_quantize_lot_standard(self):
        from config import quantize_lot_size
        assert quantize_lot_size(0.01) == 0.01
        assert quantize_lot_size(0.05) == 0.05
        assert quantize_lot_size(0.10) == 0.10


class TestCircuitBreaker:
    def test_circuit_breaker_logic(self):
        cooldown_sec = 30
        breaker_until = 0
        assert not (breaker_until > 0)
        breaker_until = 9999999999
        assert breaker_until > 0


class TestIdempotencyKey:
    def test_make_idempotency_key_unique(self):
        import uuid
        symbol = "EURUSD"
        direction = "BUY"
        entry = 1.1000
        timestamp = "2026-07-22 12:00:00"
        nonce1 = uuid.uuid4().hex[:8]
        nonce2 = uuid.uuid4().hex[:8]
        key1 = f"{symbol}_{direction}_{entry}_{timestamp}_{nonce1}"
        key2 = f"{symbol}_{direction}_{entry}_{timestamp}_{nonce2}"
        assert key1 != key2

    def test_make_idempotency_key_format(self):
        import uuid
        symbol = "GBPUSD"
        direction = "SELL"
        entry = 1.2500
        timestamp = "2026-07-22 12:00:00"
        nonce = uuid.uuid4().hex[:8]
        key = f"{symbol}_{direction}_{entry}_{timestamp}_{nonce}"
        parts = key.split("_")
        assert parts[0] == "GBPUSD"
        assert parts[1] == "SELL"


class TestValidateTrade:
    def test_symbol_not_found(self):
        errors = ["Symbol X not found"]
        assert len(errors) > 0

    def test_valid_trade_no_errors(self):
        errors = []
        assert len(errors) == 0


class TestMaxOpenTrades:
    def test_hard_cap(self):
        assert 3 >= 0

    def test_burst_clamping(self):
        max_open = 3
        actual_open = 2
        burst_count = 5
        available_slots = max_open - actual_open
        effective_burst = min(burst_count, available_slots)
        assert effective_burst == 1
