import MetaTrader5 as mt5
from datetime import datetime, timedelta
mt5.initialize()

a = mt5.account_info()
print(f"Balance: ${a.balance:.2f} | Equity: ${a.equity:.2f}")
print(f"Total Drawdown: ${a.balance - 10000:.2f} ({(a.balance - 10000)/10000*100:.2f}%)")
print()

# Get deals from last hour
now = datetime.now()
from_date = now - timedelta(hours=2)
deals = mt5.history_deals_get(from_date, now)
if deals:
    wins = 0
    losses = 0
    total_win = 0
    total_loss = 0
    print(f"=== Closed Trades (last 2h) - {len([d for d in deals if d.type in [0,1]])} trades ===")
    for d in deals:
        if d.type in [0, 1]:
            direction = "BUY" if d.type == 0 else "SELL"
            if d.profit >= 0:
                wins += 1
                total_win += d.profit
            else:
                losses += 1
                total_loss += d.profit
            print(f"  {d.symbol} | {direction} Lot:{d.volume} | PnL: ${d.profit:.2f}")
    total = wins + losses
    print(f"\n  W:{wins} (${total_win:.2f}) | L:{losses} (${total_loss:.2f}) | Net: ${total_win+total_loss:.2f}")
    if total > 0:
        print(f"  Win Rate: {wins/total*100:.0f}%")
else:
    print("No deals found in last 2 hours")

print()
positions = mt5.positions_get()
if positions:
    print(f"=== Open Positions ({len(positions)}) ===")
    total = 0
    for p in positions:
        d = "BUY" if p.type == 0 else "SELL"
        print(f"  {p.symbol} | {d} Lot:{p.volume} | PnL: ${p.profit:.2f}")
        total += p.profit
    print(f"  Unrealized: ${total:.2f}")
else:
    print("No open positions")

mt5.shutdown()
