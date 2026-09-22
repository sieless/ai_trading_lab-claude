import MetaTrader5 as mt5
import json
import math
import time
from datetime import datetime

mt5.initialize()

info = mt5.symbol_info("XAUUSD")
acc = mt5.account_info()

entry = round(info.ask, 2)
stop_loss = 4330.00
take_profit = 4400.00
volume = 0.02

print(f"Account: Balance=${acc.balance:.2f} Equity=${acc.equity:.2f}")
print(f"XAUUSD: Bid={info.bid} Ask={info.ask}")
print(f"\n{'='*60}")
print("PLACING XAUUSD BUY TRADE")
print(f"{'='*60}")
print(f"Direction:    BUY")
print(f"Entry:        ${entry}")
print(f"Stop Loss:    ${stop_loss}")
print(f"Take Profit:  ${take_profit}")
print(f"Volume:       {volume} lots")
print(f"Risk:         {(entry-stop_loss)*volume*100:.2f} USD ({((entry-stop_loss)*volume*100/acc.balance)*100:.2f}%)")
print(f"R:R:          1:{(take_profit-entry)/(entry-stop_loss):.1f}")
print(f"\nSupporting Analysis:")
print(f"  Order Block:  $4,335-$4,350 (bullish, price above)")
print(f"  CHoCH:        Bullish at $4,335 (broke bearish structure)")
print(f"  Liquidity:    Swept $4,287-$4,300 (buy-side)")
print(f"  Target:       $4,400-$4,440 (sell-side liquidity)")
print(f"  Context:      CPI dodge, 100 SMA reclaimed")

# Build and send order
request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": "XAUUSD",
    "volume": volume,
    "type": mt5.ORDER_TYPE_BUY,
    "price": info.ask,
    "sl": stop_loss,
    "tp": take_profit,
    "deviation": 10,
    "magic": 123456,
    "comment": "BUY XAUUSD",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": mt5.ORDER_FILLING_FOK,
}

print("\nSending order...")
result = mt5.order_send(request)

if result and result.retcode == mt5.TRADE_RETCODE_DONE:
    print(f"\n[OK] TRADE PLACED!")
    print(f"  Ticket: {result.order}")
    print(f"  Deal: {result.deal}")
    print(f"  Symbol: {result.symbol}")
    print(f"  Type: BUY")
    print(f"  Volume: {result.volume}")
    print(f"  Price: {result.price}")
    print(f"  SL: {result.sl}")
    print(f"  TP: {result.tp}")
    
    trade_data = {
        "ticket": str(result.order),
        "entry_time": datetime.now().isoformat(),
        "entry_price": entry,
        "original_sl": stop_loss,
        "take_profit": take_profit,
        "lot_size": volume,
        "direction": "BUY",
        "strategy": "Bullish CHoCH + Bollinger Bounce + Order Block",
        "risk_percent": round(((entry-stop_loss)*volume*100/acc.balance)*100, 2),
        "setup": "CPI dodge, 100 SMA reclaim, bullish CHoCH at $4,335"
    }
    try:
        with open("open_trades.json", "r") as f:
            trades = json.load(f)
    except:
        trades = {}
    trades[result.order] = trade_data
    with open("open_trades.json", "w") as f:
        json.dump(trades, f, indent=2)
    print("\nTrade state saved.")
    
    # Verify
    time.sleep(1)
    positions = mt5.positions_get()
    xau_pos = [p for p in positions if 'XAU' in p.symbol]
    if xau_pos:
        print(f"\nVerified XAUUSD position:")
        for p in xau_pos:
            print(f"  Vol:{p.volume} | Open:${p.price_open:.2f} | SL:${p.sl:.2f} | TP:${p.tp:.2f} | PnL:${p.profit:.2f}")
else:
    error_info = f"retcode={result.retcode}, comment={result.comment}" if result else "None"
    print(f"\n[FAIL] Order failed: {error_info}")
    print("\nMANUAL EXECUTE in MT5:")
    print(f"  Symbol: XAUUSD | Type: BUY | Vol: {volume}")
    print(f"  Entry: {entry} | SL: {stop_loss} | TP: {take_profit}")

# Also verify with order_check first (backup)
check = mt5.order_check(request)
if check and check.retcode == 0:
    print(f"\nOrder check: VALID (margin={check.margin})")

mt5.shutdown()
print("\nDone.")
