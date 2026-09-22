# ============================================
# DATA AGENT - PHASE 1
# Fetches live prices from MetaTrader 5
# Implements FileLock to prevent file corruption
# ============================================

import MetaTrader5 as mt5
import json
import time
import os
from datetime import datetime, timedelta
from filelock import FileLock
from config import SYMBOLS, SYNTHETIC_SYMBOLS, WEEKEND_SYMBOLS, CHAT_LOG
from state_manager import heartbeat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("DataAgent")


def calculate_atr(symbol, period=14, timeframe=mt5.TIMEFRAME_M5):
    """Calculate Average True Range for a symbol."""
    try:
        # Get enough candles for ATR calculation
        from_time = datetime.now() - timedelta(hours=2)
        to_time = datetime.now()
        rates = mt5.copy_rates_range(symbol, timeframe, from_time, to_time)

        if rates is None or len(rates) < period + 1:
            return None

        # Calculate True Range
        true_ranges = []
        for i in range(1, len(rates)):
            high = rates[i]['high']
            low = rates[i]['low']
            prev_close = rates[i - 1]['close']

            tr = max(
                high - low,
                abs(high - prev_close),
                abs(low - prev_close)
            )
            true_ranges.append(tr)

        # Calculate ATR as EMA of True Range
        if len(true_ranges) < period:
            return None

        atr = sum(true_ranges[:period]) / period
        for tr in true_ranges[period:]:
            atr = (atr * (period - 1) + tr) / period

        return round(atr, 5)

    except Exception as e:
        logger.debug(f"ATR calculation failed for {symbol}: {e}")
        return None

def get_prices():
    prices = {}
    all_symbols = list(SYMBOLS) + list(SYNTHETIC_SYMBOLS)

    for symbol in all_symbols:
        try:
            mt5.symbol_select(symbol, True)
            tick = mt5.symbol_info_tick(symbol)
            if tick and tick.ask > 0:
                price_data = {
                    "bid":    tick.bid,
                    "ask":    tick.ask,
                    "spread": round(tick.ask - tick.bid, 5),
                    "time":   datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }

                # Add ATR for forex symbols (not synthetics)
                if symbol in SYMBOLS:
                    atr = calculate_atr(symbol)
                    if atr is not None:
                        price_data["atr"] = atr

                prices[symbol] = price_data
        except:
            pass
    return prices

def save_prices(prices):
    try:
        with FileLock("market_data.json.lock", timeout=5):
            with open("market_data.json", "w") as f:
                json.dump(prices, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving prices: {e}")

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
        logger.error(f"Error saving account info: {e}")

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
        logger.error(f"Error posting to chat: {e}")


def run():
    logger.info("DataAgent started - Phase 1")

    if not mt5.initialize():
        logger.error("Could not connect to MetaTrader 5")
        return

    account = mt5.account_info()
    if account:
        logger.info(f"Connected: Account {account.login} | Balance: ${account.balance} | Server: {account.server}")

    start_health_server("DataAgent", 8081)
    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("DataAgent", pid=os.getpid())
                _last_hb = now
            prices = get_prices()
            account_info = get_account_info()
            save_account_info(account_info)

            if prices:
                save_prices(prices)
                forex_count = sum(1 for s in prices if s in SYMBOLS)
                synth_count = sum(1 for s in prices if s in SYNTHETIC_SYMBOLS)

                logger.info(f"Prices updated: {forex_count} forex | {synth_count} synthetic")

                for symbol in SYMBOLS:
                    if symbol in prices:
                        data = prices[symbol]
                        logger.info(f"{symbol}: Bid={data['bid']} Ask={data['ask']}")

                synth_shown = 0
                for symbol in SYNTHETIC_SYMBOLS:
                    if symbol in prices and synth_shown < 3:
                        data = prices[symbol]
                        logger.info(f"{symbol}: Price={data['ask']}")
                        synth_shown += 1

                if account_info:
                    logger.info(f"Account balance: ${account_info.get('balance', 0):,.2f} | Equity: ${account_info.get('equity', 0):,.2f}")

                forex_summary = ", ".join([f"{s.replace('.0','')}: {d['ask']}" for s, d in prices.items() if s in SYMBOLS])
                post_to_chat(f"Prices updated: {forex_summary} | {synth_count} synthetic live")
            else:
                logger.warning("No prices received")
                post_to_chat("WARNING: Could not fetch prices from MetaTrader")

            time.sleep(60)

        except KeyboardInterrupt:
            logger.info("DataAgent stopped by user")
            break
        except Exception as e:
            logger.error(f"Error: {e}")
            time.sleep(10)

    mt5.shutdown()

if __name__ == "__main__":
    run()