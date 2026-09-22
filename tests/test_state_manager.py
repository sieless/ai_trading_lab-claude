import json
import pytest
from datetime import datetime


class TestHeartbeat:
    def test_heartbeat_insert(self, in_memory_db):
        cursor = in_memory_db.cursor()
        cursor.execute(
            "INSERT INTO agent_heartbeat (agent, last_seen, status, pid) VALUES (?, ?, ?, ?)",
            ("TestAgent", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ALIVE", 1234)
        )
        in_memory_db.commit()
        cursor.execute("SELECT * FROM agent_heartbeat WHERE agent=?", ("TestAgent",))
        row = cursor.fetchone()
        assert row is not None
        assert row[0] == "TestAgent"
        assert row[2] == "ALIVE"

    def test_heartbeat_upsert(self, in_memory_db):
        cursor = in_memory_db.cursor()
        cursor.execute(
            "INSERT INTO agent_heartbeat (agent, last_seen, status, pid) VALUES (?, ?, ?, ?)",
            ("AgentX", "2024-01-01 00:00:00", "DEAD", 0)
        )
        in_memory_db.commit()
        cursor.execute("""
            INSERT INTO agent_heartbeat (agent, last_seen, status, pid) VALUES (?, ?, ?, ?)
            ON CONFLICT(agent) DO UPDATE SET last_seen=excluded.last_seen, status='ALIVE', pid=excluded.pid
        """, ("AgentX", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ALIVE", 5678))
        in_memory_db.commit()
        cursor.execute("SELECT status, pid FROM agent_heartbeat WHERE agent=?", ("AgentX",))
        row = cursor.fetchone()
        assert row[0] == "ALIVE"
        assert row[1] == 5678


class TestIdempotency:
    def test_check_idempotency_not_found(self, in_memory_db):
        cursor = in_memory_db.cursor()
        cursor.execute(
            "SELECT 1 FROM sent_orders WHERE idempotency_key=?",
            ("nonexistent_key",)
        )
        assert cursor.fetchone() is None

    def test_check_idempotency_found(self, in_memory_db):
        cursor = in_memory_db.cursor()
        cursor.execute(
            "INSERT INTO sent_orders (idempotency_key, order_id, symbol, direction, lot_size, status) VALUES (?, ?, ?, ?, ?, ?)",
            ("test_key_123", 1001, "EURUSD", "BUY", 0.01, "SENT")
        )
        in_memory_db.commit()
        cursor.execute("SELECT 1 FROM sent_orders WHERE idempotency_key=?", ("test_key_123",))
        assert cursor.fetchone() is not None

    def test_record_order_sent(self, in_memory_db):
        cursor = in_memory_db.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO sent_orders (idempotency_key, order_id, symbol, direction, lot_size, status) VALUES (?, ?, ?, ?, ?, ?)",
            ("dup_key", 2001, "GBPUSD", "SELL", 0.02, "SENT")
        )
        in_memory_db.commit()
        cursor.execute("SELECT order_id FROM sent_orders WHERE idempotency_key=?", ("dup_key",))
        row = cursor.fetchone()
        assert row[0] == 2001


class TestDecisions:
    def test_log_decision(self, in_memory_db):
        cursor = in_memory_db.cursor()
        cursor.execute(
            "INSERT INTO decisions (signal_json, risk_decision_json, model_used, order_id) VALUES (?, ?, ?, ?)",
            ('{"signal":"BUY"}', '{"approved":true}', "llama3.1", 3001)
        )
        in_memory_db.commit()
        cursor.execute("SELECT * FROM decisions WHERE order_id=?", (3001,))
        row = cursor.fetchone()
        assert row is not None
        assert row[5] == "llama3.1"
        assert json.loads(row[2]) == {"signal": "BUY"}
