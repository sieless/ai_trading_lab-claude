# ============================================
# SESSION AGENT
# Monitors current trading session
# Updates all agents when session changes
# Switches between scalp/swing/weekend modes
# ============================================

import json
import time
from datetime import datetime
import MetaTrader5 as mt5
from config import CHAT_LOG
from session_manager import get_session_info, save_session_data


def read_chat():
    try:
        with open(CHAT_LOG, "r") as f:
            return json.load(f)
    except:
        return []


def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent":   "SessionAgent",
        "message": message,
        "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    with open(CHAT_LOG, "w") as f:
        json.dump(chat, f, indent=2)


def run():
    print("=" * 55)
    print("SESSION AGENT STARTED")
    print("Monitoring trading sessions automatically")
    print("Switching strategy based on market hours")
    print("=" * 55)
    print()

    if not mt5.initialize():
        print("ERROR: Could not connect to MetaTrader 5")
        return

    last_session   = None
    last_mode      = None

    while True:
        try:
            info = get_session_info()
            save_session_data(info)

            current_session = info["session"]
            current_mode    = info["mode"]

            # Detect session change
            if current_session != last_session:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                      f"SESSION CHANGED: {last_session} -> {current_session}")
                print(f"  Mode:          {current_mode}")
                print(f"  Nairobi time:  {info['nairobi_time']}")
                print(f"  Symbol:        {info['primary_symbol']}")
                print(f"  Timeframe:     {info['timeframe']}")
                print(f"  TP target:     {info['tp_pips']} pips")
                print(f"  Min conf:      {info['min_confidence']}%")
                print(f"  Max trades:    {info['max_trades']}")
                print(f"  Description:   {info['description']}")
                print()

                if last_session is not None:
                    post_to_chat(
                        f"Session changed: {last_session} to "
                        f"{current_session} | Mode: {current_mode} | "
                        f"Symbol: {info['primary_symbol']} | "
                        f"{info['description']}"
                    )

                last_session = current_session
                last_mode    = current_mode

            else:
                # Print status every 5 minutes
                print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                      f"{current_session} | {current_mode} | "
                      f"Nairobi: {info['nairobi_time']} | "
                      f"Symbol: {info['primary_symbol']} | "
                      f"Trade: {info['good_to_trade']}")

            time.sleep(60)

        except KeyboardInterrupt:
            print("\nSession Agent stopped")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(30)

    mt5.shutdown()


if __name__ == "__main__":
    run()