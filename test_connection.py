import MetaTrader5 as mt5

# Connect to MetaTrader 5
if not mt5.initialize():
    print("MetaTrader 5 failed to connect")
    quit()

print("Connected to MetaTrader 5 successfully")

# Get live price for BTCUSD
symbol = "BTCUSD"
tick = mt5.symbol_info_tick(symbol)

if tick:
    print("Symbol:", symbol)
    print("Current Buy Price:", tick.ask)
    print("Current Sell Price:", tick.bid)
else:
    print("Could not get price for", symbol)
    print("Trying EURUSD instead...")
    tick = mt5.symbol_info_tick("EURUSD")
    if tick:
        print("EURUSD Buy Price:", tick.ask)

# Disconnect
mt5.shutdown()
print("Done.")

