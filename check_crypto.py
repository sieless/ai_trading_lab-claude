import MetaTrader5 as mt5

mt5.initialize()

# Crypto-related symbols from your account
crypto_symbols = [
    "BTC", "BTCL", "BTCO", "BTCW", "BTCZ", "BTCM", "BTCS", "BTCT",
    "BTCI", "BTCC", "HBTC", "YBTC", "FBTC", "GBTC",
    "ETH", "ETHD", "ETHE", "ETHT", "ETHU", "ETHW",
    "AETH", "BETH", "FETH", "SETH", "WETH"
]

print("Checking live crypto prices...")
print("-" * 40)

live_symbols = []
for symbol in crypto_symbols:
    tick = mt5.symbol_info_tick(symbol)
    if tick and tick.ask > 0:
        print(f"LIVE: {symbol} | Ask: {tick.ask} | Bid: {tick.bid}")
        live_symbols.append(symbol)

print("-" * 40)
print(f"Found {len(live_symbols)} live symbols: {live_symbols}")

mt5.shutdown()