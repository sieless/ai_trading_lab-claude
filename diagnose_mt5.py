import MetaTrader5 as mt5
import json
import time

mt5.initialize()

# === CHECK TERMINAL STATUS ===
ti = mt5.terminal_info()
print("=== TERMINAL STATUS ===")
print(f"Connected: {ti.connected}")
print(f"Trade Allowed: {ti.trade_allowed}")
print(f"Balance: {mt5.account_info().balance}")
print(f"Equity: {mt5.account_info().equity}")

# === CHECK FOR OPEN POSITIONS ===
positions = mt5.positions_get()
print(f"\n=== OPEN POSITIONS ({len(positions)}) ===")
if positions:
    for p in positions:
        print(f"  Ticket:{p.ticket} | {p.symbol} | {'BUY' if p.type==0 else 'SELL'} | Vol:{p.volume} | Open:${p.price_open:.2f} | SL:${p.sl:.2f} | TP:${p.tp:.2f} | PnL:${p.profit:.2f}")
else:
    print("  None")

# === TRY DIFFERENT ORDER APPROACH ===
print("\n=== TRYING ALTERNATIVE ORDER METHODS ===")

symbol = "XAUUSD"
info = mt5.symbol_info(symbol)

# Method 1: position_open (simpler API)
print("\n1. Trying position_open...")
try:
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": 0.02,
        "type": mt5.ORDER_TYPE_BUY,
        "price": info.ask,
        "sl": 4330.00,
        "tp": 4400.00,
        "deviation": 10,
        "magic": 123456,
        "comment": "XAUUSD BUY - Manual test",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_RETURN,
    }
    result = mt5.order_send(request)
    if result:
        print(f"  Result: retcode={result.retcode}, comment={result.comment}")
    else:
        print(f"  Result: None")
        print(f"  Last error: {mt5.last_error()}")
except Exception as e:
    print(f"  Exception: {e}")

# Method 2: Try ORDER_FILLING_IOC
print("\n2. Trying ORDER_FILLING_IOC...")
try:
    request["type_filling"] = mt5.ORDER_FILLING_IOC
    result = mt5.order_send(request)
    if result:
        print(f"  Result: retcode={result.retcode}, comment={result.comment}")
    else:
        print(f"  Result: None")
except Exception as e:
    print(f"  Exception: {e}")

# Method 3: Check what filling modes are supported
print(f"\n3. Symbol filling modes:")
print(f"  Filling mode flag: {info.filling_mode}")
print(f"  Filling mode value: {info.filling_mode}")
if info.filling_mode == 1:
    print("  Mode: FOK")
elif info.filling_mode == 2:
    print("  Mode: IOC")
elif info.filling_mode == 3:
    print("  Mode: FOK + IOC")
else:
    print("  Mode: RETURN (default)")

# Check for trade restrictions
print(f"\n4. Account trade mode: {mt5.account_info().trade_mode}")
print(f"5. Account login: {mt5.account_info().login}")
print(f"6. Account server: {mt5.account_info().server}")

# Check if there's a specific error
last_error = mt5.last_error()
if last_error:
    print(f"\nLast error code: {last_error}")

mt5.shutdown()
print("\nDone.")
