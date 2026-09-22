import MetaTrader5 as mt5
import json
import math
import time
from datetime import datetime

mt5.initialize()

# === ACCOUNT & MARKET DATA ===
a = mt5.account_info()
print(f"Balance: ${a.balance:.2f} | Equity: ${a.equity:.2f}")

symbols = mt5.symbols_get()
xau = [s for s in symbols if 'XAU' in s.name]
info = mt5.symbol_info(xau[0].name)

current_ask = info.ask
current_bid = info.bid

print(f"XAUUSD: Bid={current_bid} Ask={current_ask} Spread={info.spread}")
print(f"Filling mode: FOK (1)")

# === TRADE PARAMETERS ===
entry = round(current_ask, 2)
stop_loss = 4330.00   # Below 100 SMA ($4,335) / Bullish Order Block
take_profit_1 = 4400.00  # Round number / resistance
take_profit_2 = 4440.00  # Equal highs / major resistance

# Conservative lot: 0.02 for $10k account with 1.5% risk
# Risk: (4346.56 - 4330) * 0.02 * 100 = $16 * 2 = $32 risk
# That's only 0.34% risk. Let me use 0.05 lots for ~1% risk
# Risk per 0.01 lot = $16.50 * 0.01 * 100 = wait...
# Actually: SL distance = 4346.56 - 4330 = $16.56 per oz
# 1 standard lot = 100 oz. So risk per lot = $1656
# For 0.02 lots = $33.12 risk (0.35% of balance)
# For 0.05 lots = $82.80 risk (0.88% of balance)
# For 0.08 lots = $132.48 risk (1.41% of balance)

risk_percent = 1.5
account_balance = a.balance
risk_amount = account_balance * (risk_percent / 100)
risk_per_lot = (entry - stop_loss) * 100  # per standard lot
desired_lot = risk_amount / risk_per_lot

lot_step = info.volume_step
quantized_lot = math.floor(desired_lot / lot_step) * lot_step
quantized_lot = max(info.volume_min, min(quantized_lot, 0.1))

# Cap at 0.05 to be conservative with 4 open positions already
quantized_lot = min(quantized_lot, 0.05)

print(f"\n{'='*60}")
print("TRADE SETUP")
print(f"{'='*60}")
print(f"Direction:    BUY")
print(f"Entry:        ${entry}")
print(f"Stop Loss:    ${stop_loss}")
print(f"TP1:          ${take_profit_1}")
print(f"TP2:          ${take_profit_2}")
print(f"Lot Size:     {quantized_lot:.2f}")
print(f"Risk:         {risk_percent}% = ${risk_amount:.2f}")
print(f"R:R (TP1):    1:{(take_profit_1-entry)/(entry-stop_loss):.1f}")
print(f"R:R (TP2):    1:{(take_profit_2-entry)/(entry-stop_loss):.1f}")

# === PLACE ORDER WITH FOK FILLING ===
print(f"\n{'='*60}")
print("PLACING ORDER...")
print(f"{'='*60}")

request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": "XAUUSD",
    "volume": quantized_lot,
    "type": mt5.ORDER_TYPE_BUY,
    "price": entry,
    "sl": stop_loss,
    "tp": take_profit_1,
    "deviation": 10,
    "magic": 123456,
    "comment": "BUY XAUUSD - Bullish CHoCH + BB bounce + OB $4,335-350",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": mt5.ORDER_FILLING_FOK,  # FIXED: Use FOK
}

result = mt5.order_send(request)

if result and result.retcode == mt5.TRADE_RETCODE_DONE:
    print(f"\n[OK] TRADE SUCCESSFULLY PLACED!")
    print(f"   Symbol: XAUUSD")
    print(f"   Direction: BUY")
    print(f"   Volume: {quantized_lot} lots")
    print(f"   Entry: ${entry}")
    print(f"   SL: ${stop_loss}")
    print(f"   TP1: ${take_profit_1}")
    print(f"   Magic: 123456")
    print(f"   Ticket: {result.order}")
    print(f"   Deal: {result.deal}")
    
    # Save trade data
    trade_data = {
        "ticket": str(result.order),
        "deal": str(result.deal) if hasattr(result, 'deal') else "",
        "entry_time": datetime.now().isoformat(),
        "entry_price": entry,
        "original_sl": stop_loss,
        "tp1": take_profit_1,
        "tp2": take_profit_2,
        "lot_size": quantized_lot,
        "direction": "BUY",
        "strategy": "Bullish CHoCH + Bollinger Bounce + Order Block + Liquidity Sweep",
        "risk_percent": risk_percent,
        "setup": "CPI dodge, 100 SMA reclaim, bullish CHoCH at $4,335, BB lower band bounce"
    }
    
    try:
        with open("open_trades.json", "r") as f:
            trades = json.load(f)
    except:
        trades = {}
    trades[result.order] = trade_data
    with open("open_trades.json", "w") as f:
        json.dump(trades, f, indent=2)
    
    # Verify
    time.sleep(1)
    positions = mt5.positions_get()
    if positions:
        print(f"\n=== VERIFICATION ({len(positions)} positions) ===")
        for p in positions:
            if 'XAU' in p.symbol:
                print(f"  {p.symbol} | BUY | Vol:{p.volume} | Open:${p.price_open:.2f} | SL:${p.sl:.2f} | TP:${p.tp:.2f} | PnL:${p.profit:.2f}")
else:
    error_msg = f"retcode={result.retcode}, comment={result.comment}" if result else "None result"
    print(f"\n[FAIL] Order failed: {error_msg}")
    print(f"\nMANUAL TRADE PARAMETERS (copy and execute in MT5):")
    print(f"  Symbol:     XAUUSD")
    print(f"  Type:       MARKET BUY")
    print(f"  Volume:     {quantized_lot} lots")
    print(f"  Entry:      {entry}")
    print(f"  Stop Loss:  {stop_loss}")
    print(f"  Take Profit: {take_profit_1}")
    print(f"  Comment:    BUY XAUUSD - Bullish CHoCH + BB bounce + OB $4,335-350")

mt5.shutdown()
print("\nDone.")
