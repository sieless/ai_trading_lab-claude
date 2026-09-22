# ============================================
# HEARTBEAT & AGENT STATUS CLEANUP UTILITY
# Resets DEAD status for valid agents and purges
# obsolete test agent heartbeat records.
# ============================================

import os
import glob
import json
import sqlite3
from pathlib import Path
from state_manager import TELEMETRY_DB_PATH, HEARTBEAT_RAM_DIR

VALID_AGENTS = {
    "SessionAgent", "DataAgent", "DerivAgent", "NewsAgent",
    "FearGreedAgent", "StrategyAgent", "RiskAgent", "NotificationAgent",
    "PerformanceTracker", "MetaEvaluator", "ExecutionAgent", "SupervisorAgent",
    "DiagnosisAgent"
}

def cleanup():
    print("=== Cleaning Up Heartbeats & Agent Statuses ===")
    
    # 1. Clean telemetry.db
    if os.path.exists(TELEMETRY_DB_PATH):
        try:
            conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
            c = conn.cursor()
            
            # Reset DEAD or ERROR status for valid agents back to ALIVE
            c.execute("UPDATE agent_heartbeat SET status='ALIVE', error_count=0 WHERE status IN ('DEAD', 'ERROR') AND agent IN ({})".format(
                ','.join('?' for _ in VALID_AGENTS)
            ), list(VALID_AGENTS))
            print(f"  [DB] Reset status for valid agents: {c.rowcount} rows updated.")
            
            # Delete orphaned / unregistered agents (e.g. TestAgent)
            c.execute("DELETE FROM agent_heartbeat WHERE agent NOT IN ({})".format(
                ','.join('?' for _ in VALID_AGENTS)
            ), list(VALID_AGENTS))
            print(f"  [DB] Purged orphaned agents: {c.rowcount} rows deleted.")
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"  [DB ERROR] {e}")

    # 2. Clean RAM tmp files
    ram_dir = Path(HEARTBEAT_RAM_DIR)
    if ram_dir.exists():
        for f in ram_dir.glob("heartbeat_*.tmp"):
            agent_name = f.stem.replace("heartbeat_", "")
            if agent_name not in VALID_AGENTS:
                try:
                    f.unlink()
                    print(f"  [RAM] Removed orphaned tmp file: {f.name}")
                except Exception as e:
                    print(f"  [RAM ERROR] Could not remove {f.name}: {e}")
            else:
                try:
                    data = json.loads(f.read_text())
                    if data.get("status") in ("DEAD", "ERROR"):
                        data["status"] = "ALIVE"
                        f.write_text(json.dumps(data))
                        print(f"  [RAM] Reset status for {agent_name}")
                except Exception:
                    pass

    print("=== Cleanup Complete ===")

if __name__ == "__main__":
    cleanup()
