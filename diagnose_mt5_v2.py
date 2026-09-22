import MetaTrader5 as mt5
import time

mt5.initialize()

# === DETAILED ERROR CHECKING ===
print("=== MT5 DIAGNOSTICS ===")

# Check last error
last_err = mt5.last_error()
print(f"Last error: {last_err}")

# Check terminal info
ti = mt5.terminal_info()
print(f"\nTerminal Info:")
print(f"  Connected: {ti.connected}")
print(f"  Trade Allowed: {ti.trade_allowed}")
print(f"  Timeout: {ti.timeout}")

# Check account
acc = mt5.account_info()
print(f"\nAccount Info:")
print(f"  Balance: {acc.balance}")
print(f"  Equity: {acc.equity}")
print(f"  Credit: {acc.credit}")
print(f"  Profit: {acc.profit}")
print(f"  Margin Free: {acc.margin_free}")
print(f"  Margin Level: {acc.margin_level}")
print(f"  Trade Mode: {acc.trade_mode}")
print(f"  Login: {acc.login}")
print(f"  Server: {acc.server}")

# Check symbol info
info = mt5.symbol_info("XAUUSD")
print(f"\nSymbol Info:")
print(f"  Bid: {info.bid}")
print(f"  Ask: {info.ask}")
print(f"  Volume: {info.volume}")
print(f"  Spread: {info.spread}")
print(f"  Filling: {info.filling_mode}")
print(f"  Expiration: {info.expiration}")
print(f"  Trade Mode: {info.trade_mode}")

# Check positions
positions = mt5.positions_get()
print(f"\nOpen Positions: {len(positions)}")
for p in positions:
    print(f"  {p.ticket} | {p.symbol} | {'BUY' if p.type==0 else 'SELL'} | Vol:{p.volume} | Open:${p.price_open:.2f} | SL:${p.sl:.2f} | TP:${p.tp:.2f} | PnL:${p.profit:.2f} | Comment:{p.comment}")

# Try sending a simple market order with full debug
print("\n=== TRADING TEST ===")

# First, check if we can get deals
from datetime import datetime, timedelta
now = datetime.now()
one_hour_ago = now - timedelta(hours=1)
deals = mt5.history_deals_get(one_hour_ago, now)
print(f"Recent deals (last 1h): {len(deals) if deals else 0}")

# Try a minimal trade request
request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": "XAUUSD",
    "volume": 0.01,
    "type": mt5.ORDER_TYPE_BUY,
    "price": info.ask,
    "sl": 4330.0,
    "tp": 4400.0,
    "deviation": 10,
    "magic": 123456,
    "comment": "TEST BUY",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": mt5.ORDER_FILLING_FOK,
}

# Check if order is valid
result = mt5.order_check(request)
if result:
    print(f"\nOrder Check:")
    print(f"  Retcode: {result.retcode}")
    print(f"  Comment: {result.comment}")
    print(f"  Margin: {result.margin}")
    print(f"  Price: {result.price}")
    print(f"  Profit: {result.profit}")
    print(f"  Request: {result.request}")
else:
    print(f"\nOrder Check: None")
    print(f"  Last error: {mt5.last_error()}")

# Try the actual order
print("\nAttempting order_send...")
result = mt5.order_send(request)
print(f"  Result type: {type(result)}")
print(f"  Result: {result}")
if result:
    print(f"  retcode: {result.retcode}")
    print(f"  comment: {result.comment}")
    print(f"  deal: {result.deal}")
    print(f"  order: {result.order}")

# Check for any pending orders
pending = mt5.orders_get()
print(f"\nPending Orders: {len(pending) if pending else 0}")

mt5.shutdown()
print("\nDone.")
