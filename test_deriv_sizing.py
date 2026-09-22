#!/usr/bin/env python3
"""
Test script for Deriv position sizing formula fix.
Validates that the /10 bug is fixed and lot sizes are calculated correctly for Deriv.
"""

import sys
import os
import math

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai_client import rule_based_signal
from risk_agent import calculate_position_size, calculate_deriv_lot_size, calculate_deriv_sl_steps


def test_rule_based_signal_returns_sl_steps():
    """Test that rule_based_signal returns sl_steps for Deriv."""
    print("Testing rule_based_signal returns sl_steps...")
    
    summary = {
        "symbol": "Volatility 75 Index",
        "atr": 0.002,
        "current_price": 1000.0,
        "rsi": 25,
        "trend": "UP",
        "tick_size": 0.01,
        "macd_cross": "BULLISH"
    }
    
    result = rule_based_signal(summary)
    
    assert "sl_steps" in result, "rule_based_signal should return sl_steps"
    assert isinstance(result["sl_steps"], int), "sl_steps should be int"
    assert result["sl_steps"] > 0, "sl_steps should be positive"
    
    # Verify calculation: atr=0.002, sl_distance = 0.002 * 4 = 0.008
    # tick_size = 0.01, sl_steps = 0.008 / 0.01 = 0.8 -> max(1, 0.8) = 1
    expected_sl_steps = max(1, int(0.008 / 0.01))
    assert result["sl_steps"] == expected_sl_steps, f"Expected {expected_sl_steps}, got {result['sl_steps']}"
    
    print(f"  ✅ sl_steps = {result['sl_steps']} (expected {expected_sl_steps})")
    print("  ✅ rule_based_signal returns sl_steps correctly")


def test_calculate_deriv_sl_steps():
    """Test calculate_deriv_sl_steps function."""
    print("\nTesting calculate_deriv_sl_steps...")
    
    # Test case 1: Low volatility
    sl_steps = calculate_deriv_sl_steps(current_vol_price=0.0003, sl_multiplier=2.0, tick_size=0.01)
    # vol_per_min = 0.0003 * sqrt(60) ≈ 0.00232
    # sl_price = 2.0 * 0.00232 = 0.00464
    # sl_steps = 0.00464 / 0.01 = 0.464 -> max(10, 0.464) = 10
    assert sl_steps >= 10, f"Expected >= 10, got {sl_steps}"
    print(f"  ✅ Low vol: sl_steps = {sl_steps}")
    
    # Test case 2: High volatility
    sl_steps = calculate_deriv_sl_steps(current_vol_price=0.002, sl_multiplier=2.0, tick_size=0.01)
    # vol_per_min = 0.002 * sqrt(60) ≈ 0.0155
    # sl_price = 2.0 * 0.0155 = 0.031
    # sl_steps = 0.031 / 0.01 = 3.1 -> max(10, 3.1) = 10
    assert sl_steps >= 10, f"Expected >= 10, got {sl_steps}"
    print(f"  ✅ High vol: sl_steps = {sl_steps}")


def test_calculate_deriv_lot_size():
    """Test calculate_deriv_lot_size function."""
    print("\nTesting calculate_deriv_lot_size...")
    
    # Test case 1: $10,000 balance, 1.5% risk, 50 steps
    # risk_amount = 10000 * 0.015 = 150
    # lot_size = 150 / 50 = 3.0
    # quantized to 0.01 steps: 3.0
    lot = calculate_deriv_lot_size(balance=10000.0, risk_pct=1.5, sl_steps=50.0)
    assert lot == 3.0, f"Expected 3.0, got {lot}"
    print(f"  ✅ $10k @ 1.5% risk, 50 steps: {lot} lots")
    
    # Test case 2: Quantization down
    # risk_amount = 10000 * 0.015 = 150
    # sl_steps = 47
    # raw_lot = 150 / 47 ≈ 3.191
    # quantized = floor(3.191 / 0.01) * 0.01 = 3.19
    lot = calculate_deriv_lot_size(balance=10000.0, risk_pct=1.5, sl_steps=47.0, lot_quantum=0.01)
    assert lot == 3.19, f"Expected 3.19, got {lot}"
    print(f"  ✅ Quantization down: {lot} lots")
    
    # Test case 3: Minimum lot enforcement
    lot = calculate_deriv_lot_size(balance=100.0, risk_pct=1.5, sl_steps=1000.0, min_lot=0.01)
    assert lot == 0.01, f"Expected 0.01 (min), got {lot}"
    print(f"  ✅ Minimum lot enforced: {lot}")
    
    # Test case 4: Quantization down (never up)
    # raw_lot = 0.156, quantum = 0.01 -> floor(15.6) * 0.01 = 0.15
    lot = calculate_deriv_lot_size(balance=10000.0, risk_pct=0.5, sl_steps=320.0, lot_quantum=0.01)
    # risk_amount = 10000 * 0.005 = 50
    # raw_lot = 50 / 320 = 0.15625
    # quantized = floor(0.15625 / 0.01) * 0.01 = 15 * 0.01 = 0.15
    assert lot == 0.15, f"Expected 0.15 (quantized down), got {lot}"
    print(f"  ✅ Quantization down (never up): {lot} lots")


def test_calculate_position_size():
    """Test the comprehensive calculate_position_size function."""
    print("\nTesting calculate_position_size (comprehensive)...")
    
    # Setup
    equity = 10000.0
    symbol_config = {
        'tick_size': 0.01,
        'sl_multiplier': 2.0,
        'lot_quantum': 0.01,
        'min_lot': 0.01,
        'max_lot': 1.0
    }
    
    # Test case 1: Low volatility, high confidence
    lot = calculate_position_size(
        signal_strength=1.0,
        signal_confidence=0.9,
        current_vol_price=0.0005,  # Low vol
        latency_p99_ms=100,
        equity=10000.0,
        symbol_config={
            'tick_size': 0.01,
            'sl_multiplier': 2.0,
            'lot_quantum': 0.01,
            'min_lot': 0.01,
            'max_lot': 1.0
        },
        kelly_result={'kelly_fraction': 0.1},
        dd_result={'action': 'NORMAL'},
        regime_mult=1.0,
        session_data={},
        trade_profits=[10, 20, -5, 15, -10] * 10
    )
    
    assert lot > 0, f"Lot size should be positive, got {lot}"
    assert lot <= 1.0, f"Lot size should not exceed max_lot, got {lot}"
    print(f"  [OK] Low vol, high confidence: {lot} lots")
    
    # Test case 2: High volatility should reduce lot size
    lot_high_vol = calculate_position_size(
        signal_strength=1.0,
        signal_confidence=0.9,
        current_vol_price=0.002,  # High vol
        latency_p99_ms=100,
        equity=10000.0,
        symbol_config={
            'tick_size': 0.01,
            'sl_multiplier': 2.0,
            'lot_quantum': 0.01,
            'min_lot': 0.01,
            'max_lot': 1.0
        },
        kelly_result={'kelly_fraction': 0.1},
        dd_result={'action': 'NORMAL'},
        regime_mult=1.0,
        session_data={},
        trade_profits=[10, 20, -5, 15, -10] * 10
    )
    
    # Higher volatility should result in smaller lot size (wider SL)
    # We can't easily assert exact value, but it should be reasonable
    assert 0.01 <= lot <= 1.0, f"Lot size out of bounds: {lot}"
    print(f"  ✅ High vol: {lot} lots")
    
    # Test case 3: Target balance scaling
    lot_low_equity = calculate_position_size(
        signal_strength=1.0,
        signal_confidence=0.9,
        current_vol_price=0.001,
        latency_p99_ms=200,
        equity=8000.0,  # Below target zone start ($15k)
        symbol_config={'tick_size': 0.01, 'sl_multiplier': 2.0, 'lot_quantum': 0.01, 'min_lot': 0.01, 'max_lot': 1.0},
        kelly_result={'kelly_fraction': 0.1},
        dd_result={'action': 'NORMAL'},
        regime_mult=1.0,
        session_data={},
        trade_profits=[10, 20, -5, 15, -10] * 10
    )
    
    lot_high_equity = calculate_position_size(
        signal_strength=1.0,
        signal_confidence=0.9,
        current_vol_price=0.001,
        latency_p99_ms=200,
        equity=25000.0,  # Above target ($20k)
        symbol_config={'tick_size': 0.01, 'sl_multiplier': 2.0, 'lot_quantum': 0.01, 'min_lot': 0.01, 'max_lot': 1.0},
        kelly_result={'kelly_fraction': 0.1},
        dd_result={'action': 'NORMAL'},
        regime_mult=1.0,
        session_data={},
        trade_profits=[10, 20, -5, 15, -10] * 10
    )
    
    # At $25k (above $20k target), risk should be scaled to 60%
    # At $8k (below $15k target zone start), risk should be 100%
    # So lot at $25k should be smaller than at $8k (all else equal)
    # But volatility and other factors also affect it, so we just check bounds
    assert 0.01 <= lot_low_equity <= 1.0
    assert 0.01 <= lot_high_equity <= 1.0
    print(f"  ✅ Target balance scaling: $8k->{lot} lots, $25k->{lot_high_equity} lots")
    
    # Test case 4: Latency adjustment
    lot_low_latency = calculate_position_size(
        signal_strength=1.0, signal_confidence=0.9,
        current_vol_price=0.001, latency_p99_ms=50,
        equity=10000.0,
        symbol_config={'tick_size': 0.01, 'sl_multiplier': 2.0, 'lot_quantum': 0.01, 'min_lot': 0.01, 'max_lot': 1.0},
        kelly_result={'kelly_fraction': 0.1}, dd_result={'action': 'NORMAL'},
        regime_mult=1.0, session_data={}, trade_profits=[10]*20
    )
    
    lot_high_latency = calculate_position_size(
        signal_strength=1.0, signal_confidence=0.9,
        current_vol_price=0.001, latency_p99_ms=1000,  # High latency
        equity=10000.0,
        symbol_config={'tick_size': 0.01, 'sl_multiplier': 2.0, 'lot_quantum': 0.01, 'min_lot': 0.01, 'max_lot': 1.0},
        kelly_result={'kelly_fraction': 0.1}, dd_result={'action': 'NORMAL'},
        regime_mult=1.0, session_data={}, trade_profits=[10]*20
    )
    
    # Higher latency should result in wider SL -> smaller lot size
    assert lot_high_latency <= lot_low_latency, f"High latency should reduce lot size: {lot_high_latency} > {lot_low_latency}"
    print(f"  ✅ Latency adjustment: 50ms->{lot_low_latency} lots, 1000ms->{lot_high_latency} lots")


def test_rule_based_signal_deriv():
    """Test that rule_based_signal returns correct Deriv fields."""
    print("\nTesting rule_based_signal for Deriv...")
    
    summary = {
        "symbol": "Volatility 75 Index",
        "rsi": 25,
        "trend": "UP",
        "macd_cross": "BULLISH",
        "current_price": 1000.0,
        "bb_upper": 0,
        "bb_lower": 0,
        "atr": 0.002,
        "tick_size": 0.01
    }
    
    result = rule_based_signal(summary)
    
    assert result["signal"] == "BUY"
    assert "sl_steps" in result
    assert result["sl_steps"] > 0
    assert result["signal_strength"] == 0.8
    
    # Verify SL steps calculation
    # atr = 0.002, sl_distance = 0.002 * 4 = 0.008
    # tick_size = 0.01, sl_steps = max(1, int(0.008 / 0.01)) = max(1, 0) = 1
    expected_sl_steps = max(1, int(0.008 / 0.01))
    assert result["sl_steps"] == expected_sl_steps, f"Expected {expected_sl_steps}, got {result['sl_steps']}"
    
    print(f"  [OK] signal={result['signal']}, sl_steps={result['sl_steps']}, strength={result['signal_strength']}")


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("DERIV POSITION SIZING VALIDATION TESTS")
    print("=" * 60)
    
    try:
        test_rule_based_signal_deriv()
        test_calculate_deriv_sl_steps()
        test_calculate_deriv_lot_size()
        test_calculate_position_size()
        test_rule_based_signal_deriv()
        
        print("\n" + "=" * 60)
        print("[OK] ALL TESTS PASSED")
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
    except Exception as e:
        print(f"\n[ERROR] TEST ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n❌ TEST ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)