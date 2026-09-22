import pytest
import sqlite3
import json
import sys
import os
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def in_memory_db():
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA journal_mode=WAL")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS agent_heartbeat (
                    agent TEXT PRIMARY KEY, last_seen TEXT, status TEXT,
                    pid INTEGER, error_count INTEGER DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS sent_orders (
                    idempotency_key TEXT PRIMARY KEY, order_id INTEGER,
                    symbol TEXT, direction TEXT, lot_size REAL,
                    sent_at TEXT, status TEXT DEFAULT 'PENDING')""")
    c.execute("""CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT,
                    signal_json TEXT, risk_decision_json TEXT,
                    debate_log TEXT, model_used TEXT, order_id INTEGER)""")
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def mock_mt5():
    with patch("MetaTrader5") as mock:
        mock.initialize.return_value = True
        mock.terminal_info.return_value = MagicMock(name="MetaTrader", trade_allowed=True)
        mock.account_info.return_value = MagicMock(login=12345, balance=10.0)
        mock.symbol_info.return_value = MagicMock(
            trade_stops_level=10, point=0.00001, digits=5,
            volume_min=0.01, volume_max=100.0, volume_step=0.01,
            trade_tick_value=0.1, filling_mode=1, spread=10
        )
        mock.symbol_info_tick.return_value = MagicMock(bid=1.1000, ask=1.1005)
        mock.positions_get.return_value = []
        yield mock


@pytest.fixture
def mock_llm():
    with patch("ai_client.AIClient") as mock:
        instance = mock.return_value
        instance.generate_structured.return_value = MagicMock(
            model_dump=lambda: {
                "signal": "BUY", "reason": "Test signal",
                "confidence": 80, "entry": 1.1000,
                "stop_loss": 1.0950, "take_profit": 1.1100,
                "burst_count": 1
            }
        )
        instance.test.return_value = "OK (mock)"
        yield instance
