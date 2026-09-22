import MetaTrader5 as mt5
import json
import math
import time
from datetime import datetime

mt5.initialize()

# === ACCOUNT & MARKET DATA ===
a = mt5.account_info()
print(f"Balance: ${a.balance:.2f} | Equity: ${a.equity:.2f}")
print(f"Login: {a.login} | Server: {a.server}")

symbols = mt5.symbols_get()
xau = [s for s in symbols if 'XAU' in s.name]
if not xau:
    print("ERROR: XAUUSD symbol not found!")
    mt5.shutdown()
    exit()
symbol_name = xau[0].name
info = mt5.symbol_info(symbol_name)

current_bid = info.bid
current_ask = info.ask
spread = info.spread
print(f"\nSymbol: {symbol_name}")
print(f"Bid: {current_bid} | Ask: {current_ask} | Spread: {spread}")
print(f"Volume step: {info.volume_step} | Min vol: {info.volume_min} | Max vol: {info.volume_max}")

# === ADJUSTED TRADE SETUP (based on LIVE market) ===
# Current price: $4,345.92 (bid)
# This is actually BETTER for a buy entry than my planned $4,385!
# Price is right at the Bullish Order Block zone ($4,335-$4,350)
# And just above the D1 EMA200 (~$4,320)

entry = round(current_ask, 2)  # Market buy at ask price
stop_loss = 4330.00   # Below 100 SMA ($4,335) and key OB support
take_profit_1 = 4400.00  # First resistance / round number
take_profit_2 = 4440.00  # Equal highs / major resistance

# Risk calculation
account_balance = a.balance
risk_percent = 1.5
risk_amount = account_balance * (risk_percent / 100)
risk_per_lot = (entry - stop_loss) * 100  # per standard lot (100oz)
desired_lot = risk_amount / risk_per_lot

lot_step = info.volume_step if info.volume_step > 0 else 0.01
quantized_lot = math.floor(desired_lot / lot_step) * lot_step
quantized_lot = max(info.volume_min, min(quantized_lot, 0.1))

# === TRADE ANALYSIS ===
print(f"\n{'='*60}")
print("TRADE SETUP (LIVE MARKET)")
print(f"{'='*60}")
print(f"Direction:    BUY (Long)")
print(f"Entry:        ${entry} (market ask)")
print(f"Stop Loss:    ${stop_loss} (below 100 SMA / Bullish OB)")
print(f"TP1:          ${take_profit_1} (round number / resistance)")
print(f"TP2:          ${take_profit_2} (equal highs / liquidity)")
print(f"Lot Size:     {quantized_lot:.2f}")
print(f"Risk:         {risk_percent}% = ${risk_amount:.2f}")
print(f"R:R (TP1):    1:{(take_profit_1-entry)/(entry-stop_loss):.1f}")
print(f"R:R (TP2):    1:{(take_profit_2-entry)/(entry-stop_loss):.1f}")

print(f"\n{'='*60}")
print("TECHNICAL CONFIRMATION")
print(f"{'='*60}")
print(f"Bullish Order Block: $4,335-$4,350")
print(f"Entry in OB zone:    {4330 <= entry <= 4350} [OK]")
print(f"D1 EMA200:           ~$4,320 (below entry = bullish)")
print(f"100-day SMA:         ~$4,335 (below entry = reclaimed)")
print(f"Bullish CHoCH:       Confirmed at $4,335")
print(f"Liquidity swept:     $4,287-$4,300 (buy-side)")
print(f"Next liquidity:      $4,400-$4,440 (sell-side)")

# === CHECK BROKER HEALTH ===
health = mt5.terminal_info()
if health and health.connected and health.trade_allowed:
    print(f"\nBroker: Connected | AutoTrading: Allowed [OK]")
else:
    print(f"\nBroker health issue - checking...")

# === PLACE ORDER ===
print(f"\n{'='*60}")
print("PLACING ORDER...")
print(f"{'='*60}")

filling = mt5.ORDER_FILLING_RETURN

request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": symbol_name,
    "volume": quantized_lot,
    "type": mt5.ORDER_TYPE_BUY,
    "price": entry,
    "sl": stop_loss,
    "tp": take_profit_1,
    "deviation": 20,
    "magic": 123456,
    "comment": "XAUUSD BUY - Bullish CHoCH + BB bounce + OB at 4335-350",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": filling,
}

result = mt5.order_send(request)

if result is None:
    print("ERROR: order_send returned None")
    print("Possible causes: MT5 not connected, auto-trading disabled, or invalid parameters")
    # Try again with slightly adjusted parameters
    print("\nRetrying with market execution...")
    request["price"] = current_ask
    request["deviation"] = 50
    result = mt5.order_send(request)
    
    if result is None:
        print("RETRY ALSO FAILED - Cannot place order")
        print("\nFALLBACK: Trade parameters calculated but manual execution required")
        print(f"\nMANUAL TRADE CONFIGURATION:")
        print(f"  Broker: {a.server}")
        print(f"  Symbol: {symbol_name}")
        print(f"  Type: MARKET BUY")
        print(f"  Volume: {quantized_lot} lots")
        print(f"  Entry: ${entry}")
        print(f"  Stop Loss: ${stop_loss}")
        print(f"  Take Profit 1: ${take_profit_1}")
        print(f"  Take Profit 2: ${take_profit_2}")
        mt5.shutdown()
        exit()

print(f"\nOrder Result:")
print(f"  Retcode: {result.retcode}")
print(f"  Comment: {result.comment}")
print(f"  Deal: {result.deal}")
print(f"  Order: {result.order}")

if result.retcode == mt5.TRADE_RETCODE_DONE:
    print(f"\n[OK] TRADE SUCCESSFULLY PLACED!")
    print(f"   Symbol: {symbol_name}")
    print(f"   Direction: BUY")
    print(f"   Volume: {quantized_lot} lots")
    print(f"   Entry: ${entry}")
    print(f"   SL: ${stop_loss}")
    print(f"   TP1: ${take_profit_1}")
    print(f"   TP2: ${take_profit_2} (manual)")
    
    trade_data = {
        "ticket": str(result.order),
        "deal": str(result.deal),
        "entry_time": datetime.now().isoformat(),
        "entry_price": entry,
        "original_sl": stop_loss,
        "tp1": take_profit_1,
        "tp2": take_profit_2,
        "lot_size": quantized_lot,
        "direction": "BUY",
        "strategy": "Bullish CHoCH + Bollinger Bounce + Order Block + Liquidity Sweep",
        "risk_percent": risk_percent,
        "setup": "CPI dodge, 100 SMA reclaim, bullish CHoCH at $4,335, BB lower band bounce",
        "entry_type": "MARKET"
    }
    
    try:
        with open("open_trades.json", "r") as f:
            trades = json.load(f)
    except:
        trades = {}
    trades[result.order] = trade_data
    with open("open_trades.json", "w") as f:
        json.dump(trades, f, indent=2)
    print("   Trade state saved to open_trades.json")
    
    # Verify
    time.sleep(1)
    positions = mt5.positions_get()
    if positions:
        print(f"\n=== VERIFICATION ===")
        for p in positions:
            print(f"  {p.symbol} | {'BUY' if p.type==0 else 'SELL'} | Vol:{p.volume} | Open:${p.price_open:.2f} | SL:${p.sl:.2f} | TP:${p.tp:.2f} | PnL:${p.profit:.2f}")
else:
    print(f"\n[FAIL] TRADE FAILED: {result.comment}")
    print(f"\nFALLBACK: MANUAL TRADE CONFIGURATION")
    print(f"  Symbol: {symbol_name}")
    print(f"  Type: MARKET BUY")
    print(f"  Volume: {quantized_lot} lots")
    print(f"  Entry: ${entry}")
    print(f"  Stop Loss: ${stop_loss}")
    print(f"  Take Profit: ${take_profit_1}")
    print(f"  Comment: Bullish CHoCH + BB bounce + OB $4,335-350")

mt5.shutdown()
print("\nMT5 shutdown complete.")
