import MetaTrader5 as mt5

mt5.initialize()

print("Checking Deriv synthetic indices...")
print("-" * 50)

# Common Deriv synthetic index names
synthetic_keywords = [
    "Volatility", "Crash", "Boom", "Step", "Jump",
    "Bear", "Bull", "Range", "Vol", "V10", "V25",
    "V50", "V75", "V100", "1HZ", "DEX", "OTC"
]

all_symbols = mt5.symbols_get()
found = []

for s in all_symbols:
    name = s.name
    for keyword in synthetic_keywords:
        if keyword.lower() in name.lower():
            tick = mt5.symbol_info_tick(name)
            if tick and tick.ask > 0:
                print(f"LIVE: {name:<30} Ask: {tick.ask}")
                found.append(name)
                break

print("-" * 50)
print(f"Found {len(found)} live synthetic symbols")

if not found:
    print("No synthetic indices found.")
    print("Checking all live symbols instead...")
    print()
    for s in all_symbols:
        tick = mt5.symbol_info_tick(s.name)
        if tick and tick.ask > 0:
            print(f"LIVE: {s.name}")

mt5.shutdown()
