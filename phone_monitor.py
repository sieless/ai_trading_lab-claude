# ============================================
# AGI TRADING LAB - PHONE MONITOR
# Run this on Android phone using Pydroid 3
# Connects to your Telegram bot to show
# live status of your trading lab on PC
#
# SETUP:
# 1. Install Pydroid 3 from Google Play
# 2. Install 'requests' via Pydroid pip menu
# 3. Fill in BOT_TOKEN and CHAT_ID below
# 4. Tap Play to run
# 5. Open Telegram and type /status
# ============================================

import requests
import json
import time
from datetime import datetime

# ============================================
# PASTE YOUR DETAILS HERE
# ============================================
BOT_TOKEN = "paste-your-telegram-bot-token-here"
CHAT_ID   = "923378494"   # Your confirmed chat ID
# ============================================

BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_message(text):
    """Send a message to yourself on Telegram"""
    url  = f"{BASE_URL}/sendMessage"
    data = {"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"}
    try:
        r = requests.post(url, data=data, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f"Send error: {e}")
        return False


def get_updates(offset=None):
    """Get new messages sent to the bot"""
    url    = f"{BASE_URL}/getUpdates"
    params = {"timeout": 10, "limit": 50}
    if offset:
        params["offset"] = offset
    try:
        r = requests.get(url, params=params, timeout=15)
        if r.status_code == 200:
            return r.json().get("result", [])
    except Exception as e:
        print(f"Get updates error: {e}")
    return []


def get_lab_status():
    """
    Reads the latest LAB_STATUS data posted by the PC.
    The PC notification_agent posts a DATA: prefixed
    message every 5 minutes with full system status.
    """
    try:
        url    = f"{BASE_URL}/getUpdates"
        params = {"limit": 100}
        r      = requests.get(url, params=params, timeout=10)

        if r.status_code != 200:
            return None

        updates = r.json().get("result", [])

        # Find the most recent DATA: message from PC
        for update in reversed(updates):
            msg  = update.get("message", {})
            text = msg.get("text", "")

            if text.startswith("DATA:"):
                json_str = text[5:]  # Remove DATA: prefix
                try:
                    data = json.loads(json_str)
                    if data.get("type") == "LAB_STATUS":
                        return data
                except:
                    pass

    except Exception as e:
        print(f"Status fetch error: {e}")

    # Return defaults if no live data found
    return {
        "balance":          0,
        "profit_today":     0,
        "trades_today":     0,
        "progress_pct":     0,
        "session":          "PC may be offline or no status posted yet",
        "mode":             "Unknown",
        "symbol":           "Unknown",
        "good_to_trade":    False,
        "signal":           "No data",
        "signal_symbol":    "Unknown",
        "confidence":       0,
        "risk_decision":    "No data",
        "news_impact":      "Unknown",
        "safe_to_trade":    False,
        "fear_greed_value": 50,
        "fear_greed_label": "Unknown",
        "open_trades":      [],
        "timestamp":        "Never"
    }


def format_status(data):
    """Format a readable status dashboard message"""
    now      = datetime.now().strftime("%H:%M:%S")
    last_upd = data.get("timestamp", "Unknown")

    msg  = f"<b>AGI LAB DASHBOARD - {now}</b>\n"
    msg += "=" * 28 + "\n"

    # Account section
    balance  = data.get("balance", 0)
    profit   = data.get("profit_today", 0)
    sign     = "+" if profit >= 0 else ""
    target   = data.get("progress_pct", 0)
    trades   = data.get("trades_today", 0)

    msg += f"\n<b>Account</b>\n"
    msg += f"  Balance:   ${balance:,.2f}\n"
    msg += f"  P/L Today: {sign}${profit:,.2f}\n"
    msg += f"  Progress:  {target}% of daily target\n"
    msg += f"  Trades:    {trades} today\n"

    # Session section
    session = data.get("session", "N/A")
    mode    = data.get("mode", "N/A")
    symbol  = data.get("symbol", "N/A")
    trading = data.get("good_to_trade", False)
    trade_icon = "OK" if trading else "CLOSED"

    msg += f"\n<b>Session</b>\n"
    msg += f"  {session} | {mode}\n"
    msg += f"  Symbol: {symbol}\n"
    msg += f"  Market: {trade_icon}\n"

    # Signal section
    signal   = data.get("signal", "N/A")
    sig_sym  = data.get("signal_symbol", "N/A")
    conf     = data.get("confidence", 0)
    decision = data.get("risk_decision", "N/A")

    msg += f"\n<b>Latest Signal</b>\n"
    msg += f"  {signal} {sig_sym} ({conf}%)\n"
    msg += f"  Risk: {decision}\n"

    # Market conditions
    news      = data.get("news_impact", "N/A")
    safe      = data.get("safe_to_trade", True)
    fg_val    = data.get("fear_greed_value", 50)
    fg_label  = data.get("fear_greed_label", "N/A")
    safe_icon = "Safe" if safe else "BLOCKED"

    msg += f"\n<b>Conditions</b>\n"
    msg += f"  News: {news} ({safe_icon})\n"
    msg += f"  Fear/Greed: {fg_val}/100 ({fg_label})\n"

    # Open trades
    open_trades = data.get("open_trades", [])
    msg += f"\n<b>Open Trades ({len(open_trades)})</b>\n"
    if open_trades:
        for t in open_trades[:5]:
            p   = t.get("profit", 0)
            sgn = "+" if p >= 0 else ""
            msg += (
                f"  {t.get('direction','')} "
                f"{t.get('symbol','').replace('.0','')} "
                f"P/L: {sgn}${p:.2f}\n"
            )
        if len(open_trades) > 5:
            msg += f"  ...and {len(open_trades)-5} more\n"
    else:
        msg += "  None\n"

    msg += f"\n<i>Last PC update: {last_upd}</i>\n"
    msg += "<i>/help for all commands</i>"
    return msg


def format_help():
    return (
        "<b>AGI Lab Commands</b>\n\n"
        "/status  - Full lab dashboard\n"
        "/balance - Balance and P/L only\n"
        "/trades  - Open positions\n"
        "/signal  - Latest AI signal\n"
        "/news    - News impact level\n"
        "/fg      - Fear and Greed index\n"
        "/ping    - Check if PC is alive\n"
        "/help    - This menu\n\n"
        "<i>PC sends automatic alerts for every trade.</i>\n"
        "<i>Use these commands for on-demand checks.</i>"
    )


def handle_command(text):
    """Handle a command from the user"""
    text = text.strip().lower().split()[0]  # Get first word only

    if text in ["/status", "/start"]:
        data = get_lab_status()
        return format_status(data)

    elif text == "/balance":
        data    = get_lab_status()
        balance = data.get("balance", 0)
        profit  = data.get("profit_today", 0)
        sign    = "+" if profit >= 0 else ""
        return (
            f"<b>Account Balance</b>\n"
            f"Balance:   ${balance:,.2f}\n"
            f"P/L Today: {sign}${profit:,.2f}\n"
            f"Trades:    {data.get('trades_today', 0)} today"
        )

    elif text == "/trades":
        data        = get_lab_status()
        open_trades = data.get("open_trades", [])
        if open_trades:
            msg = f"<b>Open Trades ({len(open_trades)})</b>\n"
            for t in open_trades:
                p   = t.get("profit", 0)
                sgn = "+" if p >= 0 else ""
                msg += (
                    f"{t.get('direction','')} "
                    f"{t.get('symbol','').replace('.0','')} "
                    f"@ {t.get('price','')} "
                    f"P/L: {sgn}${p:.2f}\n"
                )
            return msg
        return "No open trades right now"

    elif text == "/signal":
        data = get_lab_status()
        return (
            f"<b>Latest AI Signal</b>\n"
            f"Symbol:     {data.get('signal_symbol','N/A')}\n"
            f"Signal:     {data.get('signal','N/A')}\n"
            f"Confidence: {data.get('confidence',0)}%\n"
            f"Decision:   {data.get('risk_decision','N/A')}"
        )

    elif text == "/news":
        data = get_lab_status()
        safe = data.get("safe_to_trade", True)
        return (
            f"<b>News Impact</b>\n"
            f"Impact:       {data.get('news_impact','N/A')}\n"
            f"Safe to trade: {'YES' if safe else 'NO - BLOCKED'}"
        )

    elif text == "/fg":
        data     = get_lab_status()
        v        = data.get("fear_greed_value", 50)
        l        = data.get("fear_greed_label", "N/A")
        filled   = int(v / 5)
        bar      = chr(9608) * filled + chr(9617) * (20 - filled)
        return (
            f"<b>Fear and Greed Index</b>\n"
            f"[{bar}]\n"
            f"{v}/100 - {l}"
        )

    elif text == "/ping":
        data = get_lab_status()
        ts   = data.get("timestamp", "Unknown")
        if ts == "Unknown" or ts == "Never":
            return "PC appears to be OFFLINE or no status received yet"
        return f"PC is ONLINE\nLast status: {ts}"

    elif text == "/help":
        return format_help()

    else:
        return f"Unknown command: {text}\nType /help for available commands"


def run():
    print("=" * 40)
    print("AGI Trading Lab Phone Monitor")
    print("=" * 40)
    print(f"Bot Token: {BOT_TOKEN[:20]}...")
    print(f"Chat ID:   {CHAT_ID}")
    print()

    if BOT_TOKEN == "paste-your-telegram-bot-token-here":
        print("ERROR: Please paste your bot token at the top of this file")
        print("Get it from BotFather on Telegram")
        return

    print("Connecting to Telegram...")
    if send_message(
        "<b>Phone Monitor Connected</b>\n"
        f"Time: {datetime.now().strftime('%H:%M:%S')}\n"
        "Type /status for lab dashboard\n"
        "Type /help for all commands"
    ):
        print("Connected successfully!")
        print("Check your Telegram - startup message sent")
        print()
        print("Waiting for commands...")
        print("Type CTRL+C in Pydroid to stop")
    else:
        print("ERROR: Could not connect to Telegram")
        print("Check your BOT_TOKEN and CHAT_ID")
        return

    last_update_id = None

    while True:
        try:
            updates = get_updates(offset=last_update_id)

            for update in updates:
                last_update_id = update["update_id"] + 1
                msg  = update.get("message", {})
                text = msg.get("text", "").strip()

                # Skip DATA: messages from PC (not commands)
                if text.startswith("DATA:"):
                    continue

                if not text:
                    continue

                print(f"[{datetime.now().strftime('%H:%M:%S')}] Command: {text}")
                response = handle_command(text)
                send_message(response)

            time.sleep(2)

        except KeyboardInterrupt:
            print("\nMonitor stopped")
            send_message("Phone monitor disconnected")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    run()
