"""
Watchdog Service - Restarts trading bot if it crashes
Run this as a scheduled task every 5 minutes
"""

import subprocess
import time
import os
import json
from datetime import datetime

WORKING_DIR = r"C:\Users\Administrator\Desktop\ai_trading_lab-claude"
LOG_FILE = os.path.join(WORKING_DIR, "logs", "watchdog.log")
HEARTBEAT_FILE = os.path.join(WORKING_DIR, "heartbeat.json")
MAX_HEARTBEAT_AGE = 300  # 5 minutes

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except:
        pass

def check_heartbeat():
    """Check if execution agent heartbeat is recent"""
    try:
        if not os.path.exists(HEARTBEAT_FILE):
            return False
        with open(HEARTBEAT_FILE, "r") as f:
            data = json.load(f)
        last_seen = data.get("ExecutionAgent", {}).get("last_seen", "")
        if not last_seen:
            return False
        last_dt = datetime.strptime(last_seen, "%Y-%m-%d %H:%M:%S")
        age = (datetime.now() - last_dt).total_seconds()
        return age < MAX_HEARTBEAT_AGE
    except:
        return False

def is_paused():
    """Check if system is intentionally paused"""
    return os.path.exists(os.path.join(WORKING_DIR, "paused.flag"))

def start_bot():
    """Start the trading bot"""
    log("Starting AGI Trading Lab...")
    try:
        subprocess.Popen(
            ["python", "execution_agent.py"],
            cwd=WORKING_DIR,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        log("Bot started successfully")
        return True
    except Exception as e:
        log(f"Failed to start bot: {e}")
        return False

def main():
    if is_paused():
        log("System is paused - skipping watchdog check")
        return
    
    if check_heartbeat():
        log("Heartbeat OK - bot is running")
        return
    
    log("Bot not running or heartbeat stale - restarting...")
    start_bot()

if __name__ == "__main__":
    main()