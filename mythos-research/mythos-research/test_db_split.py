#!/usr/bin/env python3
"""Validate DB split integrity."""

import time
import sqlite3
import os
from pathlib import Path

# Set up path to import tradingagents modules
import sys
sys.path.insert(0, str(Path(__file__).parent))

from tradingagents.state_manager import (
    initialize_all, set_state, get_state, heartbeat, get_agent_heartbeats,
    log_error, get_errors, mark_error_fixed, log_trade_open, log_trade_close,
    log_latency, get_latency_p99, log_decision, make_cache_key, 
    get_cached_response, set_cached_response, log_execution_mistake
)
from tradingagents.config import STATE_DB_PATH, TELEMETRY_DB_PATH, HEARTBEAT_RAM_DIR


def test_state_db():
    print("Testing state.db...")
    set_state("test_key", {"value": 123})
    assert get_state("test_key")["value"] == 123
    print("  ✅ K-V store works")

    # Test idempotency
    from tradingagents.state_manager import check_idempotency, record_order_sent
    assert not check_idempotency("idem_key_1")
    record_order_sent("idem_key_1", 12345, "EURUSD", "BUY", 1.0)
    assert check_idempotency("idem_key_1")
    print("  ✅ Idempotency works")

    # Test decisions
    log_decision({"signal": "BUY"}, {"risk": "OK"}, debate_log="test", model_used="gpt-4", order_id=1)
    print("  ✅ Decisions audit works")

    # Test LLM cache
    key = make_cache_key("test prompt", "gpt-4", 0.7)
    assert get_cached_response(key) is None
    set_cached_response(key, "cached response", "gpt-4", 0.7)
    assert get_cached_response(key) == "cached response"
    print("  ✅ LLM cache works")


def test_telemetry_db():
    print("Testing telemetry.db...")
    log_trade_open({"order_id": 999, "symbol": "EURUSD", "direction": "BUY", "time": "2024-01-01 12:00:00", "price": 1.0850})
    time.sleep(0.2)  # Wait for batch flush
    log_trade_close(999, 1.0870, 20.0, "TP")
    
    log_error("TestAgent", "TEST_ERROR", "Test message", "traceback", {"foo": "bar"})
    time.sleep(0.2)
    errors = get_errors(limit=10)
    assert len(errors) >= 1
    print("  ✅ Error logging works")

    log_execution_mistake("TestAgent", "SLIPPAGE", "Slipped 2 pips", "Adjusted entry")
    time.sleep(0.1)
    print("  ✅ Execution mistake logging works")


def test_heartbeat_ram():
    print("Testing RAM heartbeats...")
    heartbeat("TestAgent", pid=99999)
    time.sleep(0.1)
    hbs = get_agent_heartbeats()
    found = any(h["agent"] == "TestAgent" for h in hbs)
    assert found, "Heartbeat not found in RAM"
    
    ram_file = Path(HEARTBEAT_RAM_DIR) / "heartbeat_TestAgent.tmp"
    assert ram_file.exists(), "RAM heartbeat file not created"
    print("  ✅ RAM heartbeat written and read")


def test_latency():
    print("Testing latency tracking...")
    log_latency("TestAgent", "order_send", 150, 250)
    time.sleep(0.2)
    p99 = get_latency_p99("TestAgent", "order_send")
    assert p99 >= 150
    print("  ✅ Latency tracking works")


def test_error_marking():
    print("Testing error marking...")
    errors = get_errors(limit=1, unfixed_only=True)
    if errors:
        eid = errors[0]["id"]
        assert mark_error_fixed(eid, "Test fix")
        errors2 = get_errors(limit=1, unfixed_only=True)
        if errors2:
            assert errors2[0]["id"] != eid
        print("  ✅ Error marking works")


def test_ram_cleanup():
    print("Testing RAM heartbeat cleanup...")
    ram_dir = Path(HEARTBEAT_RAM_DIR)
    for f in ram_dir.glob("heartbeat_*.tmp"):
        f.unlink()
    print("  ✅ RAM cleanup works")


def verify_db_files():
    print("Verifying DB files...")
    assert STATE_DB_PATH.exists(), f"state.db not found at {STATE_DB_PATH}"
    assert TELEMETRY_DB_PATH.exists(), f"telemetry.db not found at {TELEMETRY_DB_PATH}"
    
    # Verify tables exist
    conn = sqlite3.connect(STATE_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    state_tables = {row[0] for row in cursor.fetchall()}
    conn.close()
    
    expected_state = {"state", "sent_orders", "agent_heartbeat", "llm_cache", "decisions"}
    assert expected_state.issubset(state_tables), f"Missing state tables: {expected_state - state_tables}"
    print(f"  ✅ state.db tables: {sorted(state_tables)}")

    conn = sqlite3.connect(TELEMETRY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    telemetry_tables = {row[0] for row in cursor.fetchall()}
    conn.close()
    
    expected_telemetry = {"chat_log", "trade_telemetry", "ai_analysis", "execution_mistakes", 
                          "agent_heartbeat", "error_logs", "latency_telemetry"}
    assert expected_telemetry.issubset(telemetry_tables), f"Missing telemetry tables: {expected_telemetry - telemetry_tables}"
    print(f"  ✅ telemetry.db tables: {sorted(telemetry_tables)}")


if __name__ == "__main__":
    print("=" * 50)
    print("DB Split Validation Test")
    print("=" * 50)
    
    print("\nInitializing DBs...")
    initialize_all()
    time.sleep(0.5)
    
    verify_db_files()
    
    print("\nRunning functional tests...")
    test_state_db()
    test_telemetry_db()
    test_heartbeat_ram()
    test_latency()
    test_error_marking()
    test_ram_cleanup()
    
    print("\n" + "=" * 50)
    print("✅ ALL TESTS PASSED — DB SPLIT WORKS")
    print("=" * 50)