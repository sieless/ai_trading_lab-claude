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
from datetime import datetime
from config import CHAT_LOG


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
        print(f"  Fear and Greed fetch error: {e}")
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
        with open(CHAT_LOG, "r") as f:
            return json.load(f)
    except:
        return []


def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent":   "FearGreedAgent",
        "message": message,
        "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    with open(CHAT_LOG, "w") as f:
        json.dump(chat, f, indent=2)


def display_gauge(value):
    """Show a simple visual gauge in the console"""
    filled = int(value / 5)
    empty  = 20 - filled
    bar    = "#" * filled + "-" * empty
    return f"[{bar}] {value}/100"


def run():
    print("=" * 55)
    print("FEAR AND GREED AGENT STARTED")
    print("Crypto market sentiment - updates every 10 minutes")
    print("Source: alternative.me/crypto/fear-and-greed-index")
    print("=" * 55)
    print("Press CTRL+C to stop")
    print()

    while True:
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                  f"Fetching Fear and Greed Index...")

            fg_data = fetch_fear_greed()

            if fg_data:
                value          = fg_data["value"]
                label          = fg_data["label"]
                interpretation = interpret_sentiment(value)

                save_fear_greed_data(fg_data, interpretation)

                print(f"  Index:       {display_gauge(value)}")
                print(f"  Label:       {label}")
                print(f"  Sentiment:   {interpretation['sentiment']}")
                print(f"  Crypto Bias: {interpretation['crypto_bias']}")
                print(f"  Risk Level:  {interpretation['risk_level']}")
                print(f"  Lot Adjust:  {interpretation['lot_adjustment']}x")
                print(f"  Guidance:    {interpretation['guidance']}")
                print()

                post_to_chat(
                    f"Fear and Greed: {value}/100 ({label}) | "
                    f"Sentiment: {interpretation['sentiment']} | "
                    f"Crypto bias: {interpretation['crypto_bias']} | "
                    f"Lot adjust: {interpretation['lot_adjustment']}x"
                )

            else:
                print(f"  Could not fetch index - using neutral")
                print()

                # Save neutral data so system does not crash
                neutral = {
                    "fear_greed": {
                        "value":      50,
                        "label":      "Neutral",
                        "fetched_at": datetime.now().strftime(
                            "%Y-%m-%d %H:%M:%S")
                    },
                    "interpretation": interpret_sentiment(50),
                    "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                with open(FEAR_GREED_FILE, "w") as f:
                    json.dump(neutral, f, indent=2)

            print(f"  Next update in 10 minutes...")
            print()
            time.sleep(600)

        except KeyboardInterrupt:
            print("\nFear and Greed Agent stopped")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(60)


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