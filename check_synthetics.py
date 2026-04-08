import MetaTrader5 as mt5

mt5.initialize()

print("Checking synthetic indices on your Derived account...")
print()

# Updated list using correct full names with .0 suffix
synthetics = [
    "Volatility 5 Index.0",
    "Volatility 10 Index.0",
    "Volatility 10 (1s) Index.0",
    "Volatility 15 (1s) Index.0",
    "Volatility 25 Index.0",
    "Volatility 25 (1s) Index.0",
    "Volatility 30 (1s) Index.0",
    "Volatility 50 Index.0",
    "Volatility 50 (1s) Index.0",
    "Volatility 75 Index.0",
    "Volatility 75 (1s) Index.0",
    "Volatility 90 (1s) Index.0",
    "Volatility 100 Index.0",
    "Volatility 100 (1s) Index.0",
    "Boom 50 Index.0",
    "Boom 300 Index.0",
    "Boom 500 Index.0",
    "Boom 600 Index.0",
    "Boom 900 Index.0",
    "Boom 1000 Index.0",
    "Crash 150 Index.0",
    "Crash 500 Index.0",
    "Crash 900 Index.0",
    "Crash 1000 Index.0",
]

print("SYNTHETIC INDICES:")
found = []
for s in synthetics:
    info = mt5.symbol_info(s)
    tick = mt5.symbol_info_tick(s)
    if info and tick and tick.ask > 0:
        print(f"  FOUND:   {s:<40} Price: {tick.ask}")
        found.append(s)
    elif info:
        print(f"  EXISTS:  {s:<40} (no live price)")
    else:
        print(f"  MISSING: {s}")

print()
print(f"Total found: {len(found)}/{len(synthetics)}")
print()

print("ALL LIVE SYMBOLS ON YOUR ACCOUNT RIGHT NOW:")
all_symbols = mt5.symbols_get()
live_count = 0
for s in all_symbols:
    tick = mt5.symbol_info_tick(s.name)
    if tick and tick.ask > 0:
        print(f"  LIVE: {s.name}")
        live_count += 1

print()
print(f"Total live symbols: {live_count}")

mt5.shutdown()
