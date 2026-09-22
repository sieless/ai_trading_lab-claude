import MetaTrader5 as mt5
from datetime import datetime, timedelta

mt5.initialize()

info = mt5.symbol_info("XAUUSD")
acc = mt5.account_info()

print(f"Account: Balance=${acc.balance:.2f} Equity=${acc.equity:.2f}")
print(f"XAUUSD: Bid={info.bid} Ask={info.ask} Spread={info.spread}")
print(f"Filling mode: {info.filling_mode}")
print(f"Trade mode: {info.trade_mode}")
print(f"Volume step: {info.volume_step} | Min: {info.volume_min} | Max: {info.volume_max}")

# Build order request
request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": "XAUUSD",
    "volume": 0.02,
    "type": mt5.ORDER_TYPE_BUY,
    "price": info.ask,
    "sl": 4330.0,
    "tp": 4400.0,
    "deviation": 10,
    "magic": 123456,
    "comment": "BUY XAUUSD",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": mt5.ORDER_FILLING_FOK,
}

# Check order validity
print("\n=== ORDER CHECK ===")
check = mt5.order_check(request)
if check:
    print(f"Retcode: {check.retcode}")
    print(f"Comment: {check.comment}")
    print(f"Margin: {check.margin}")
    print(f"Price: {check.price}")
    print(f"Profit: {check.profit}")
    print(f"Valid: YES")
else:
    print(f"Order check failed: {mt5.last_error()}")

# Try ORDER_TODAY for time type
request2 = request.copy()
request2["type_time"] = mt5.ORDER_TIME_DAY
print("\n=== TRYING ORDER_TIME_DAY ===")
check2 = mt5.order_check(request2)
if check2:
    print(f"Valid: YES")
    result = mt5.order_send(request2)
    print(f"Result: {result}")
    if result:
        print(f"  retcode={result.retcode} comment={result.comment}")
else:
    print(f"Failed: {check2}")

# Try with ORDER_TIME_GTC and deviation = 0
request3 = request.copy()
request3["deviation"] = 0
request3["type_time"] = mt5.ORDER_TIME_GTC
print("\n=== TRYING deviation=0 ===")
check3 = mt5.order_check(request3)
if check3:
    print(f"Valid: YES")
    result = mt5.order_send(request3)
    if result:
        print(f"Result: retcode={result.retcode} comment={result.comment}")
else:
    print(f"Failed: {check3}")

# Try ORDER_FILLING_IOC
request4 = request.copy()
request4["type_filling"] = mt5.ORDER_FILLING_IOC
print("\n=== TRYING IOC ===")
check4 = mt5.order_check(request4)
if check4:
    print(f"Valid: YES")
    result = mt5.order_send(request4)
    if result:
        print(f"Result: retcode={result.retcode} comment={result.comment}")
else:
    print(f"Failed: {check4}")

# Try with TRADE_ACTION_PENDING
print("\n=== Checking positions ===")
positions = mt5.positions_get()
print(f"Positions: {len(positions)}")

mt5.shutdown()
print("\nDone.")
