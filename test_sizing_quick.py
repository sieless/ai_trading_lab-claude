import sys
sys.path.insert(0, '.')
from risk_agent import calculate_deriv_lot_size, calculate_deriv_sl_steps

# Test 1: Deriv SL steps
sl = calculate_deriv_sl_steps(current_vol_price=0.0003, sl_multiplier=2.0, tick_size=0.01)
print('Low vol SL steps:', sl)
assert sl >= 10

# Test 2: Deriv lot size
lot = calculate_deriv_lot_size(balance=10000.0, risk_pct=1.5, sl_steps=50.0)
print('Lot size (10k, 1.5%, 50 steps):', lot)
assert lot == 3.0

# Test 3: Quantization down
lot = calculate_deriv_lot_size(balance=10000.0, risk_pct=1.5, sl_steps=47.0, lot_quantum=0.01)
print('Quantized lot (10k, 1.5%, 47 steps):', lot)
assert lot == 3.19

# Test 4: Minimum lot enforcement
lot = calculate_deriv_lot_size(balance=100.0, risk_pct=1.5, sl_steps=1000.0, min_lot=0.01)
print('Minimum lot enforced:', lot)
assert lot == 0.01

# Test 5: Quantization down (never up)
lot = calculate_deriv_lot_size(balance=10000.0, risk_pct=0.5, sl_steps=320.0, lot_quantum=0.01)
print('Quantized down (never up):', lot)
assert lot == 0.15

print('ALL SIZING TESTS PASSED')