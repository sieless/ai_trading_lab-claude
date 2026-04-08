import MetaTrader5 as mt5

mt5.initialize()

# Get all symbols available in your account
symbols = mt5.symbols_get()

print("Your available symbols:")
print("------------------------")

# Show forex and crypto symbols
for s in symbols:
    name = s.name
    if any(x in name for x in ["USD", "BTC", "ETH", "EUR", "GBP", "JPY", "GOLD", "XAU"]):
        print(name)

mt5.shutdown()
