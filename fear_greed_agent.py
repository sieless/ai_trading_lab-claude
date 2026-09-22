# ============================================
# FEAR AND GREED AGENT
# Fetches the Crypto Fear and Greed Index
# Provides market sentiment context to
# Strategy Agent and Risk Agent
# Updates every 10 minutes
# ============================================

import requests
import json
import time
import os
from datetime import datetime
from filelock import FileLock
from config import CHAT_LOG
from state_manager import heartbeat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("FearGreedAgent")

FEAR_GREED_FILE = "fear_greed_data.json"


def fetch_fear_greed():
    """
    Fetch the current Fear and Greed Index from the free API.
    No API key required.
    Returns value 0-100 where:
    0-25   = Extreme Fear  (markets panicking - potential buy opportunity)
    26-46  = Fear          (cautious market)
    47-54  = Neutral
    55-75  = Greed         (markets confident)
    76-100 = Extreme Greed (markets overheating - potential sell signal)
    """
    try:
        url      = "https://api.alternative.me/fng/?limit=1&format=json"
        response = requests.get(url, timeout=10)

        if response.status_code == 200:
            data   = response.json()
            result = data.get("data", [{}])[0]

            value       = int(result.get("value", 50))
            label       = result.get("value_classification", "Neutral")
            timestamp   = result.get("timestamp", "")

            return {
                "value":      value,
                "label":      label,
                "timestamp":  timestamp,
                "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        else:
            return None

    except Exception as e:
        logger.error(f"Fear and Greed fetch error: {e}")
        return None


def interpret_sentiment(value):
    """
    Translate Fear and Greed value into trading guidance
    """
    if value <= 25:
        return {
            "sentiment":     "EXTREME_FEAR",
            "crypto_bias":   "POTENTIAL_BUY",
            "risk_level":    "HIGH",
            "guidance":      "Extreme fear - markets may be oversold, "
                             "contrarian buy opportunity but high risk",
            "lot_adjustment": 0.7
        }
    elif value <= 46:
        return {
            "sentiment":     "FEAR",
            "crypto_bias":   "CAUTIOUS",
            "risk_level":    "MEDIUM_HIGH",
            "guidance":      "Fear present - trade smaller positions, "
                             "avoid aggressive entries",
            "lot_adjustment": 0.8
        }
    elif value <= 54:
        return {
            "sentiment":     "NEUTRAL",
            "crypto_bias":   "NEUTRAL",
            "risk_level":    "MEDIUM",
            "guidance":      "Neutral sentiment - normal trading conditions",
            "lot_adjustment": 1.0
        }
    elif value <= 75:
        return {
            "sentiment":     "GREED",
            "crypto_bias":   "BULLISH_MOMENTUM",
            "risk_level":    "MEDIUM_LOW",
            "guidance":      "Greed present - momentum trades favoured, "
                             "watch for reversals",
            "lot_adjustment": 1.0
        }
    else:
        return {
            "sentiment":     "EXTREME_GREED",
            "crypto_bias":   "CAUTION_OVERHEATED",
            "risk_level":    "HIGH",
            "guidance":      "Extreme greed - markets overheated, "
                             "avoid buying tops, watch for reversal",
            "lot_adjustment": 0.8
        }


def save_fear_greed_data(fg_data, interpretation):
    """Save data for other agents to read"""
    combined = {
        "fear_greed":    fg_data,
        "interpretation": interpretation,
        "updated":       datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    with open(FEAR_GREED_FILE, "w") as f:
        json.dump(combined, f, indent=2)


def read_fear_greed_data():
    """Read saved Fear and Greed data"""
    try:
        with open(FEAR_GREED_FILE, "r") as f:
            return json.load(f)
    except:
        return None


def read_chat():
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "r") as f:
                return json.load(f)
    except:
        return []


def post_to_chat(message):
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            try:
                with open(CHAT_LOG, "r") as f:
                    chat = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                chat = []
            chat.append({
                "agent":   "FearGreedAgent",
                "message": message,
                "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open(CHAT_LOG, "w") as f:
                json.dump(chat[-50:], f, indent=2)
    except:
        pass


def display_gauge(value):
    """Show a simple visual gauge in the console"""
    filled = int(value / 5)
    empty  = 20 - filled
    bar    = "#" * filled + "-" * empty
    return f"[{bar}] {value}/100"


def run():
    logger.info("FearGreedAgent started")
    start_health_server("FearGreedAgent", 8087)

    _last_hb = 0
    _last_fetch = 0
    FETCH_INTERVAL = 600  # 10 minutes between updates

    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("FearGreedAgent", pid=os.getpid())
                _last_hb = now

            if now - _last_fetch >= FETCH_INTERVAL:
                logger.info("Fetching Fear and Greed Index...")
                fg_data = fetch_fear_greed()

                if fg_data:
                    value          = fg_data["value"]
                    label          = fg_data["label"]
                    interpretation = interpret_sentiment(value)

                    save_fear_greed_data(fg_data, interpretation)

                    logger.info(f"Index: {display_gauge(value)}")
                    logger.info(f"Label: {label}")
                    logger.info(f"Sentiment: {interpretation['sentiment']}")
                    logger.info(f"Crypto Bias: {interpretation['crypto_bias']}")
                    logger.info(f"Risk Level: {interpretation['risk_level']}")
                    logger.info(f"Lot Adjust: {interpretation['lot_adjustment']}x")
                    logger.info(f"Guidance: {interpretation['guidance']}")

                    post_to_chat(
                        f"Fear and Greed: {value}/100 ({label}) | "
                        f"Sentiment: {interpretation['sentiment']} | "
                        f"Crypto bias: {interpretation['crypto_bias']} | "
                        f"Lot adjust: {interpretation['lot_adjustment']}x"
                    )
                else:
                    logger.info("Could not fetch index - using neutral")
                    neutral = {
                        "fear_greed": {
                            "value":      50,
                            "label":      "Neutral",
                            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        },
                        "interpretation": interpret_sentiment(50),
                        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }
                    with open(FEAR_GREED_FILE, "w") as f:
                        json.dump(neutral, f, indent=2)

                _last_fetch = now

            time.sleep(10)

        except KeyboardInterrupt:
            logger.info("FearGreedAgent stopped")
            break
        except Exception as e:
            logger.error(f"Error: {e}")
            time.sleep(10)


import traceback

if __name__ == "__main__":
    try:
        import sys
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        run()
    except Exception as e:
        with open("fear_greed_fatal.log", "w") as f:
            f.write(traceback.format_exc())