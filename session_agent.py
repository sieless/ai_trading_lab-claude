# ============================================
# SESSION AGENT
# Monitors current trading session
# Updates all agents when session changes
# Switches between scalp/swing/weekend modes
# ============================================

import json
import time
import os
from datetime import datetime
import MetaTrader5 as mt5
from filelock import FileLock
from config import CHAT_LOG
from session_manager import get_session_info, save_session_data
from state_manager import heartbeat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("SessionAgent")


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
                "agent":   "SessionAgent",
                "message": message,
                "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open(CHAT_LOG, "w") as f:
                json.dump(chat[-50:], f, indent=2)
    except:
        pass


def run():
    logger.info("SessionAgent started")

    if not mt5.initialize():
        logger.error("Could not connect to MetaTrader 5")
        return

    start_health_server("SessionAgent", 8082)

    last_session   = None
    last_mode      = None

    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("SessionAgent", pid=os.getpid())
                _last_hb = now
            info = get_session_info()
            save_session_data(info)

            current_session = info["session"]
            current_mode    = info["mode"]

            # Detect session change
            if current_session != last_session:
                logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] "
                      f"SESSION CHANGED: {last_session} -> {current_session}")
                logger.info(f"  Mode:          {current_mode}")
                logger.info(f"  Nairobi time:  {info['nairobi_time']}")
                logger.info(f"  Symbol:        {info['primary_symbol']}")
                logger.info(f"  Timeframe:     {info['timeframe']}")
                logger.info(f"  TP target:     {info['tp_pips']} pips")
                logger.info(f"  Min conf:      {info['min_confidence']}%")
                logger.info(f"  Max trades:    {info['max_trades']}")
                logger.info(f"  Description:   {info['description']}")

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
                logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] "
                      f"{current_session} | {current_mode} | "
                      f"Nairobi: {info['nairobi_time']} | "
                      f"Symbol: {info['primary_symbol']} | "
                      f"Trade: {info['good_to_trade']}")

            time.sleep(60)

        except KeyboardInterrupt:
            logger.info("SessionAgent stopped")
            break
        except Exception as e:
            logger.error(f"Error: {e}")
            time.sleep(30)

    mt5.shutdown()


if __name__ == "__main__":
    run()