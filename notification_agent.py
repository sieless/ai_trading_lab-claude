import requests
import json
import time
from datetime import datetime
from config import CHAT_LOG, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def send_telegram(message):
    url  = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id":    TELEGRAM_CHAT_ID,
        "text":       message,
        "parse_mode": "HTML"
    }
    try:
        response = requests.post(url, data=data, timeout=10)
        if response.status_code == 200:
            return True
        else:
            print(f"  Telegram error: {response.text}")
            return False
    except Exception as e:
        print(f"  Telegram error: {e}")
        return False


def read_risk_decision():
    try:
        with open("risk_decision.json", "r") as f:
            return json.load(f)
    except:
        return None


def read_performance():
    try:
        with open("logs/daily_summary.json", "r") as f:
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
        "agent":   "NotificationAgent",
        "message": message,
        "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    with open(CHAT_LOG, "w") as f:
        json.dump(chat, f, indent=2)


def format_approved_message(decision):
    signal = decision.get("signal", {})
    perf   = read_performance()

    balance_line = ""
    if perf:
        balance_line = (
            f"\n<b>Account:</b> ${perf.get('current_balance', 0):,.2f} | "
            f"Progress: {perf.get('progress_percent', 0)}% of daily target"
        )

    return (
        f"<b>AGI TRADING LAB</b>\n\n"
        f"<b>TRADE APPROVED</b>\n\n"
        f"Symbol:      {signal.get('symbol', 'N/A')}\n"
        f"Signal:      {signal.get('signal', 'N/A')}\n"
        f"Entry:       {signal.get('entry', 'N/A')}\n"
        f"Stop Loss:   {signal.get('stop_loss', 'N/A')}\n"
        f"Take Profit: {signal.get('take_profit', 'N/A')}\n"
        f"Confidence:  {signal.get('confidence', 0)}%\n"
        f"Lot Size:    {decision.get('lot_size', 0.01)}\n\n"
        f"Reason: {signal.get('reason', 'N/A')}\n"
        f"{balance_line}\n\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"<i>Demo account only</i>"
    )


def format_rejected_message(decision):
    signal = decision.get("signal", {})
    return (
        f"<b>AGI TRADING LAB</b>\n\n"
        f"<b>TRADE REJECTED</b>\n\n"
        f"Symbol:     {signal.get('symbol', 'N/A')}\n"
        f"Signal:     {signal.get('signal', 'N/A')}\n"
        f"Confidence: {signal.get('confidence', 0)}%\n"
        f"Reason:     {decision.get('reason', 'N/A')}\n\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )


def format_target_hit_message(perf):
    return (
        f"<b>AGI TRADING LAB</b>\n\n"
        f"<b>DAILY TARGET HIT</b>\n\n"
        f"Month {perf.get('trading_month', 1)} target of "
        f"{perf.get('target_percent', 0)}% reached!\n\n"
        f"Starting Balance: ${perf.get('starting_balance', 0):,.2f}\n"
        f"Current Balance:  ${perf.get('current_balance', 0):,.2f}\n"
        f"Profit Today:     ${perf.get('profit_today', 0):,.2f}\n"
        f"Trades Today:     {perf.get('trades_today', 0)}\n\n"
        f"System continuing to trade and learn.\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )


def run():
    print("=" * 50)
    print("NOTIFICATION AGENT - FINAL VERSION")
    print("Sending alerts to your Telegram")
    print("=" * 50)
    print()

    # Wait for other agents to start and create their files
    print("Waiting 20 seconds for other agents to initialise...")
    time.sleep(20)

    # Send startup message
    print("Sending startup message to Telegram...")
    success = send_telegram(
        "<b>AGI Trading Lab Started</b>\n\n"
        "All agents are now running.\n"
        "You will receive alerts for:\n"
        "- Approved trades\n"
        "- Rejected signals (high confidence only)\n"
        "- Daily target reached\n\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        "<i>Demo account only - research purposes</i>"
    )

    if success:
        print("  Startup message sent - check your Telegram")
    else:
        print("  Could not send - check token and chat ID in config.py")

    print()
    print("Press CTRL+C to stop")
    print()

    last_decision_time  = None
    last_target_alert   = None
    target_alerted      = False

    while True:
        try:
            # Check risk decision
            decision = read_risk_decision()

            if decision:
                decision_time = decision.get("time", "")
                approved      = decision.get("approved", False)

                if decision_time != last_decision_time:
                    last_decision_time = decision_time

                    if approved:
                        message = format_approved_message(decision)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                              f"Sending APPROVED alert...")
                        if send_telegram(message):
                            print("  Sent to your phone")
                            post_to_chat(
                                "Telegram alert sent: APPROVED trade")
                        print()

                    else:
                        signal     = decision.get("signal", {})
                        confidence = signal.get("confidence", 0)
                        if confidence >= 55:
                            message = format_rejected_message(decision)
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                                  f"Sending REJECTED alert...")
                            if send_telegram(message):
                                print("  Sent to your phone")
                            print()
                        else:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                                  f"Silent reject "
                                  f"(confidence {confidence}%)")

            # Check daily target
            perf = read_performance()
            if perf:
                today       = perf.get("date", "")
                target_hit  = perf.get("target_hit", False)

                if target_hit and last_target_alert != today:
                    last_target_alert = today
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                          f"DAILY TARGET HIT - Sending alert...")
                    message = format_target_hit_message(perf)
                    if send_telegram(message):
                        print("  Target hit alert sent to your phone")
                    print()

            time.sleep(10)

        except KeyboardInterrupt:
            print("\nNotification Agent stopped by user")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)


if __name__ == "__main__":
    run()
