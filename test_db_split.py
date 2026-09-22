#!/usr/bin/env python3
"""
Test script for database split validation.
Validates that the dual-DB architecture works correctly.
"""

import sys
import os
import time
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from state_manager import (
    initialize_all, set_state, get_state, heartbeat, get_agent_heartbeats,
    log_error, get_errors, mark_error_fixed, log_trade_open, log_trade_close,
    log_latency, get_latency_p99
)


def test_state_db():
    print("Testing state.db...")
    
    set_state("test_key", {"value": 123, "nested": {"a": 1}})
    result = get_state("test_key")
    assert result["value"] == 123, f"Expected 123, got {result['value']}"
    assert result["nested"]["a"] == 1
    print("  [OK] K-V store works")


def test_telemetry_db():
    print("Testing telemetry.db...")
    
    # Test trade logging
    log_trade_open({
        "order_id": 99999,
        "symbol": "EURUSD",
        "direction": "BUY",
        "time": "2024-01-01 12:00:00",
        "price": 1.0850
    })
    time.sleep(0.2)  # Wait for batch flush
    
    log_trade_close(99999, 1.0870, 20.0, "TP")
    time.sleep(0.2)
    
    # Test error logging
    log_error("TestAgent", "TEST_ERROR", "Test message", "traceback here", {"symbol": "EURUSD", "volatility": 0.001})
    time.sleep(0.2)
    
    errors = get_errors(limit=10)
    assert len(errors) >= 1, "Should have at least one error"
    assert errors[0]["agent"] == "TestAgent"
    assert errors[0]["error_type"] == "TEST_ERROR"
    assert errors[0]["context"].get("symbol") == "EURUSD"
    print("  [OK] Error logging works")


def test_heartbeat_ram():
    print("Testing RAM heartbeats...")
    
    heartbeat("TestAgent", pid=99999)
    time.sleep(0.1)
    
    hbs = get_agent_heartbeats()
    found = any(h["agent"] == "TestAgent" for h in hbs)
    assert found, "TestAgent heartbeat not found in RAM"
    
    # Use the correct RAM directory path from config
    from config import HEARTBEAT_RAM_DIR
    ram_file = Path(HEARTBEAT_RAM_DIR) / "heartbeat_TestAgent.tmp"
    assert ram_file.exists(), "RAM heartbeat file not created"
    
    # Verify content
    data = json.loads(ram_file.read_text())
    assert data["agent"] == "TestAgent"
    assert data["pid"] == 99999
    assert data["status"] == "ALIVE"
    print("  [OK] RAM heartbeat written and read correctly")


def test_latency_tracking():
    print("Testing latency tracking...")
    
    log_latency("TestAgent", "order_send", 150, 250)
    time.sleep(0.2)
    
    p99 = get_latency_p99("TestAgent", "order_send")
    assert p99 >= 150, f"Expected p99 >= 150, got {p99}"
    print("  [OK] Latency tracking works (p99={p99}ms)")


def test_error_marking():
    print("Testing error marking...")
    
    # Create some errors
    for i in range(5):
        log_error("TestAgent", "TEST_ERROR", f"Test error {i}", "traceback", {"iteration": i})
    time.sleep(0.2)
    
    errors = get_errors(limit=10, unfixed_only=True)
    assert len(errors) >= 5
    
    # Mark one as fixed
    eid = errors[0]["id"]
    assert mark_error_fixed(eid, "Test fix applied")
    
    # Verify it's marked fixed
    errors_after = get_errors(limit=10, unfixed_only=True)
    unfixed_ids = [e["id"] for e in errors_after]
    assert eid not in unfixed_ids, "Fixed error should not appear in unfixed"
    
    print("  [OK] Error marking works")


def test_ram_cleanup():
    print("Testing RAM heartbeat cleanup...")
    
    import os
    ram_dir = Path("/dev/shm/trading_heartbeats")
    for f in ram_dir.glob("heartbeat_*.tmp"):
        f.unlink()
    print("  [OK] RAM cleanup works")


def run_all_tests():
    print("=" * 60)
    print("DATABASE SPLIT VALIDATION TESTS")
    print("=" * 60)
    
    try:
        initialize_all()
        time.sleep(0.5)  # Let DBs initialize
        
        test_state_db()
        test_telemetry_db()
        test_heartbeat_ram()
        test_latency_tracking()
        test_error_marking()
        test_ram_cleanup()
        
        print("\n" + "=" * 60)
        print("[OK] ALL DB SPLIT TESTS PASSED")
        print("=" * 60)
        return True
    except AssertionError as e:
        print(f"\n[FAILED] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n[ERROR] TEST ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)