# ============================================
# SUPERVISOR AGENT - WATCHDOG
# Monitors agent heartbeats, restarts crashed agents
# Sends alerts via notification agent
# ============================================

import subprocess
import time
import os
import signal
from datetime import datetime
from state_manager import get_agent_heartbeats, mark_agent_dead, post_chat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("SupervisorAgent")

HEARTBEAT_TIMEOUT_SEC = 900
RESTART_COOLDOWN_SEC = 60
MAX_RESTARTS = 5

def startup_cleanup():
    """Reset stale DEAD/ERROR agent states from previous sessions on startup.
    
    This prevents the supervisor from immediately exhausting restart counts on
    agents that died in a prior session. Also purges ghost rows (e.g. TestAgent)
    that don't correspond to any managed agent.
    """
    import sqlite3
    from config import TELEMETRY_DB_PATH
    try:
        conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
        # Reset DEAD/ERROR rows for managed agents to UNKNOWN so they get fresh monitoring
        conn.execute(
            "UPDATE agent_heartbeat SET status='UNKNOWN', error_count=0 "
            "WHERE status IN ('DEAD', 'ERROR') AND agent IN ({})".format(
                ",".join("?" * len(AGENT_SCRIPTS))
            ),
            list(AGENT_SCRIPTS.keys())
        )
        # Delete ghost rows for agents not in our managed set
        placeholders = ",".join("?" * len(AGENT_SCRIPTS))
        conn.execute(
            f"DELETE FROM agent_heartbeat WHERE agent NOT IN ({placeholders})",
            list(AGENT_SCRIPTS.keys())
        )
        conn.commit()
        conn.close()
        logger.info("Startup cleanup: reset stale agent states")
    except Exception as e:
        logger.warning(f"Startup cleanup failed (non-fatal): {e}")

    # Also clean RAM heartbeat files for non-managed agents
    import json
    from pathlib import Path
    from config import HEARTBEAT_RAM_DIR
    ram_dir = Path(HEARTBEAT_RAM_DIR)
    if ram_dir.exists():
        for f in ram_dir.glob("heartbeat_*.tmp"):
            agent_name = f.stem.replace("heartbeat_", "")
            if agent_name not in AGENT_SCRIPTS:
                try:
                    f.unlink()
                    logger.info(f"Removed ghost heartbeat file: {f.name}")
                except Exception:
                    pass


_agent_processes = {}
_restart_counts = {}
_last_restart = {}

AGENT_SCRIPTS = {
    "SessionAgent":       "session_agent.py",
    "DataAgent":          "data_agent.py",
    "DerivAgent":         "deriv_agent.py",
    "NewsAgent":          "news_agent.py",
    "FearGreedAgent":     "fear_greed_agent.py",
    "StrategyAgent":      "strategy_agent.py",
    "RiskAgent":          "risk_agent.py",
    "NotificationAgent":  "notification_agent.py",
    "PerformanceTracker": "performance_tracker.py",
    "MetaEvaluator":      "meta_evaluation_agent.py",
    "ExecutionAgent":     "execution_agent.py",
}

def register_agent(name, process):
    _agent_processes[name] = process

def restart_agent(name):
    now = time.time()
    if name in _last_restart and now - _last_restart[name] < RESTART_COOLDOWN_SEC:
        return False

    if _restart_counts.get(name, 0) >= MAX_RESTARTS:
        logger.warning(f"{name} exceeded {MAX_RESTARTS} restarts — marking DEAD")
        mark_agent_dead(name)
        post_chat("Supervisor", f"ALERT: {name} exceeded max restarts ({MAX_RESTARTS}) — manual intervention needed")
        return False

    script = AGENT_SCRIPTS.get(name)
    if not script:
        return False

    logger.info(f"Restarting {name}...")
    try:
        process = subprocess.Popen(
            ["python", "-u", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        _agent_processes[name] = process
        _restart_counts[name] = _restart_counts.get(name, 0) + 1
        _last_restart[name] = now
        post_chat("Supervisor", f"Restarted {name} (attempt {_restart_counts[name]}/{MAX_RESTARTS})")
        logger.info(f"{name} restarted (attempt {_restart_counts[name]})")
        return True
    except Exception as e:
        logger.error(f"Failed to restart {name}: {e}")
        return False

def check_all_heartbeats():
    heartbeats = get_agent_heartbeats()
    now = datetime.now()
    issues = []

    for hb in heartbeats:
        agent = hb["agent"]
        status = hb["status"]
        last_seen = hb["last_seen"]

        # Ignore agents that are not registered/managed by SupervisorAgent
        if agent not in AGENT_SCRIPTS:
            continue

        if status == "DEAD":
            issues.append(f"{agent}: DEAD (manual intervention needed)")
            continue

        if status == "ERROR":
            issues.append(f"{agent}: ERROR state (error_count={hb['error_count']})")
            continue

        try:
            last_seen_dt = datetime.strptime(last_seen, "%Y-%m-%d %H:%M:%S")
        except:
            # Handle RAM timestamp (float) or other formats
            try:
                if isinstance(last_seen, (int, float)):
                    last_seen_dt = datetime.fromtimestamp(last_seen)
                else:
                    last_seen_dt = datetime.fromisoformat(str(last_seen).replace('Z', '+00:00'))
            except:
                last_seen_dt = None
        
        if last_seen_dt:
            elapsed = (now - last_seen_dt).total_seconds()
            if elapsed > HEARTBEAT_TIMEOUT_SEC:
                issues.append(f"{agent}: stale heartbeat ({elapsed:.0f}s ago)")
                restart_agent(agent)

    return issues

def run():
    logger.info("SupervisorAgent started")
    start_health_server("SupervisorAgent", 8092)
    startup_cleanup()

    while True:
        try:
            issues = check_all_heartbeats()
            if issues:
                for issue in issues:
                    logger.warning(issue)
            time.sleep(30)
        except KeyboardInterrupt:
            logger.info("SupervisorAgent stopped")
            break
        except Exception as e:
            logger.error(f"Supervisor error: {e}")
            time.sleep(30)

if __name__ == "__main__":
    run()
