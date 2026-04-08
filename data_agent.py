# ============================================
# DATA AGENT - PHASE 1
# Fetches live prices from MetaTrader 5
# Implements FileLock to prevent file corruption
# ============================================

import MetaTrader5 as mt5
import json
import time
from datetime import datetime
from filelock import FileLock
from config import SYMBOLS, SYNTHETIC_SYMBOLS, WEEKEND_SYMBOLS, CHAT_LOG

def get_prices():
    prices = {}
    all_symbols = list(SYMBOLS) + list(SYNTHETIC_SYMBOLS)

    for symbol in all_symbols:
        try:
            mt5.symbol_select(symbol, True)
            tick = mt5.symbol_info_tick(symbol)
            if tick and tick.ask > 0:
                prices[symbol] = {
                    "bid":    tick.bid,
                    "ask":    tick.ask,
                    "spread": round(tick.ask - tick.bid, 5),
                    "time":   datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
        except:
            pass
    return prices

def save_prices(prices):
    try:
        with FileLock("market_data.json.lock", timeout=5):
            with open("market_data.json", "w") as f:
                json.dump(prices, f, indent=2)
    except Exception as e:
        print(f"Error saving prices: {e}")

def get_account_info():
    try:
        account = mt5.account_info()
        if account:
            return {
                "balance":    account.balance,
                "equity":     account.equity,
                "profit":     account.profit,
                "margin_free": account.margin_free,
                "login":      account.login,
                "server":     account.server,
                "updated":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
    except:
        pass
    return {}

def save_account_info(info):
    try:
        with FileLock("account_info.json.lock", timeout=5):
            with open("account_info.json", "w") as f:
                json.dump(info, f, indent=2)
    except Exception as e:
        print(f"Error saving account info: {e}")

def post_to_chat(message):
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            try:
                with open(CHAT_LOG, "r") as f:
                    chat = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                chat = []

            chat.append({
                "agent":   "DataAgent",
                "message": message,
                "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            chat = chat[-50:]
            
            with open(CHAT_LOG, "w") as f:
                json.dump(chat, f, indent=2)
    except Exception as e:
        print(f"Error posting to chat: {e}")

def run():
    print("=" * 55)
    print("DATA AGENT STARTED - PHASE 1")
    print("FileLock Protection: Active")
    print("=" * 55)

    if not mt5.initialize():
        print("ERROR: Could not connect to MetaTrader 5")
        return

    account = mt5.account_info()
    if account:
        print(f"Connected: Account {account.login} | Balance: ${account.balance} | Server: {account.server}")
    print("\nPress CTRL+C to stop\n")

    while True:
        try:
            prices = get_prices()
            account_info = get_account_info()
            save_account_info(account_info)

            if prices:
                save_prices(prices)
                forex_count = sum(1 for s in prices if s in SYMBOLS)
                synth_count = sum(1 for s in prices if s in SYNTHETIC_SYMBOLS)

                print(f"[{datetime.now().strftime('%H:%M:%S')}] Prices updated: {forex_count} forex | {synth_count} synthetic")

                for symbol in SYMBOLS:
                    if symbol in prices:
                        data = prices[symbol]
                        print(f"  {symbol:<30} Bid={data['bid']}  Ask={data['ask']}")

                synth_shown = 0
                for symbol in SYNTHETIC_SYMBOLS:
                    if symbol in prices and synth_shown < 3:
                        data = prices[symbol]
                        print(f"  {symbol:<40} Price={data['ask']}")
                        synth_shown += 1

                if account_info:
                    print(f"  Account balance: ${account_info.get('balance', 0):,.2f} | Equity: ${account_info.get('equity', 0):,.2f}")

                forex_summary = ", ".join([f"{s.replace('.0','')}: {d['ask']}" for s, d in prices.items() if s in SYMBOLS])
                post_to_chat(f"Prices updated: {forex_summary} | {synth_count} synthetic live")
            else:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] WARNING: No prices received")
                post_to_chat("WARNING: Could not fetch prices from MetaTrader")

            print()
            time.sleep(60)

        except KeyboardInterrupt:
            print("\nData Agent stopped by user")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

    mt5.shutdown()

if __name__ == "__main__":
    run()