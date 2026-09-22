import requests
import json
import time
import os
import subprocess
from datetime import datetime
from filelock import FileLock
from config import CHAT_LOG, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from state_manager import heartbeat, get_agent_heartbeats
from logging_setup import setup_logger, start_health_server

logger = setup_logger("NotificationAgent")

_PAUSED = False
_last_update_id = 0


def get_updates():
    global _last_update_id
    if not TELEGRAM_BOT_TOKEN:
        return []
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
    try:
        resp = requests.get(url, params={"offset": _last_update_id + 1, "timeout": 5}, timeout=10)
        data = resp.json()
        if data.get("ok"):
            updates = data.get("result", [])
            for u in updates:
                _last_update_id = u["update_id"]
            return updates
    except Exception as e:
        logger.error(f"getUpdates error: {e}")
    return []


def handle_command(text: str) -> str:
    global _PAUSED
    cmd = text.strip().lower()

    if cmd == "/status":
        lines = ["<b>AGI Trading Lab Status</b>\n"]
        try:
            with open("logs/daily_summary.json") as f:
                perf = json.load(f)
                lines.append(f"Balance: ${perf.get('current_balance', 0):.2f}")
                lines.append(f"Profit Today: ${perf.get('profit_today', 0):.2f}")
                lines.append(f"Progress: {perf.get('progress_percent', 0)}%")
        except:
            lines.append("Balance: N/A")
        try:
            with open("open_trades.json") as f:
                trades = json.load(f)
                lines.append(f"Open Trades: {len(trades)}")
        except:
            lines.append("Open Trades: 0")
        hb = get_agent_heartbeats()
        alive = sum(1 for h in hb if h["status"] == "ALIVE") if hb else 0
        lines.append(f"Agents: {alive}/~12 alive")
        lines.append(f"Paused: {_PAUSED}")
        return "\n".join(lines)

    elif cmd == "/pause":
        _PAUSED = True
        with FileLock("paused.lock", timeout=3):
            with open("paused.flag", "w") as f:
                f.write("1")
        return "<b>System PAUSED</b>\nNo new signals will be generated."

    elif cmd == "/resume":
        _PAUSED = False
        try:
            os.remove("paused.flag")
        except:
            pass
        return "<b>System RESUMED</b>\nSignal generation active."

    elif cmd == "/closeall":
        try:
            with open("close_all.flag", "w") as f:
                f.write("1")
            return "<b>EMERGENCY</b>\nClose all flag set. ExecutionAgent will close all positions."
        except Exception as e:
            return f"Error: {e}"

    elif cmd == "/risk":
        lines = ["<b>Risk Dashboard</b>\n"]
        try:
            with open("risk_decision.json") as f:
                rd = json.load(f)
                metrics = rd.get("risk_metrics", {})
                kelly = metrics.get("kelly", {})
                var = metrics.get("var", {})
                lines.append(f"Kelly: {kelly.get('kelly_fraction', 'N/A')}")
                lines.append(f"VaR95: {var.get('var_95', 'N/A')}")
                lines.append(f"Regime: {metrics.get('regime', 'N/A')}")
        except:
            lines.append("Risk data: N/A")
        return "\n".join(lines)

    elif cmd == "/llmusage":
        lines = ["<b>LLM Usage</b>\n"]
        try:
            with open("api_tracker.json") as f:
                data = json.load(f)
                lines.append(f"Tokens saved: {data.get('tokens_saved', 0)}")
        except:
            lines.append("No LLM usage data")
        return "\n".join(lines)

    elif cmd == "/version":
        try:
            sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
        except:
            sha = "unknown"
        return f"<b>Version</b>\nCommit: {sha}\nBuild: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    return f"Unknown command: {cmd}\nAvailable: /status /pause /resume /closeall /risk /llmusage /version"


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
            logger.error(f"Telegram error: {response.text}")
            return False
    except Exception as e:
        logger.error(f"Telegram error: {e}")
        return False


def read_risk_decision():
    try:
        with FileLock("risk_decision.json.lock", timeout=5):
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
                "agent":   "NotificationAgent",
                "message": message,
                "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open(CHAT_LOG, "w") as f:
                json.dump(chat[-50:], f, indent=2)
    except:
        pass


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
    logger.info("NotificationAgent started")
    start_health_server("NotificationAgent", 8091)

    # Wait for other agents to start and create their files
    logger.info("Waiting 20 seconds for other agents to initialise...")
    time.sleep(20)

    # Send startup message
    logger.info("Sending startup message to Telegram...")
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
        logger.info("Startup message sent - check your Telegram")
    else:
        logger.error("Could not send - check token and chat ID in config.py")

    logger.info("Press CTRL+C to stop")

    last_decision_time  = None
    last_target_alert   = None
    target_alerted      = False

    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("NotificationAgent", pid=os.getpid())
                _last_hb = now
            # Check risk decision
            decision = read_risk_decision()

            if decision:
                decision_time = decision.get("time", "")
                approved      = decision.get("approved", False)

                if decision_time != last_decision_time:
                    last_decision_time = decision_time

                    if approved:
                        message = format_approved_message(decision)
                        logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] "
                                    f"Sending APPROVED alert...")
                        if send_telegram(message):
                            logger.info("Sent to your phone")
                            post_to_chat(
                                "Telegram alert sent: APPROVED trade")

                    else:
                        signal     = decision.get("signal", {})
                        confidence = signal.get("confidence", 0)
                        if confidence >= 55:
                            message = format_rejected_message(decision)
                            logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] "
                                        f"Sending REJECTED alert...")
                            if send_telegram(message):
                                logger.info("Sent to your phone")
                        else:
                            logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] "
                                        f"Silent reject "
                                        f"(confidence {confidence}%)")

            # Check daily target
            perf = read_performance()
            if perf:
                today       = perf.get("date", "")
                target_hit  = perf.get("target_hit", False)

                if target_hit and last_target_alert != today:
                    last_target_alert = today
                    logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] "
                                f"DAILY TARGET HIT - Sending alert...")
                    message = format_target_hit_message(perf)
                    if send_telegram(message):
                        logger.info("Target hit alert sent to your phone")

            # Phase 6: Poll for Telegram commands
            for update in get_updates():
                msg = update.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                text = msg.get("text", "")
                if chat_id and int(chat_id) == int(TELEGRAM_CHAT_ID) and text.startswith("/"):
                    logger.info(f"Telegram command: {text}")
                    reply = handle_command(text)
                    send_telegram(reply)

            time.sleep(10)

        except KeyboardInterrupt:
            logger.info("NotificationAgent stopped")
            break
        except Exception as e:
            logger.error(f"Error: {e}")
            time.sleep(10)


if __name__ == "__main__":
    run()
