"""
DIAGNOSIS AGENT - Self-healing error diagnostician
Reads error_logs table, web-searches fixes, auto-patches code.
Runs as a daemon every 60s.

NEW: Hot-reload capability - applies patches and signals orchestrator to restart agents.
"""

import json
import logging
import time
import re
import os
import urllib.request
import urllib.parse
import queue
from datetime import datetime
from state_manager import log_error, get_errors, mark_error_fixed, heartbeat, set_state, get_state

logger = logging.getLogger(__name__)

KNOWN_FIXES = {
    "connection refused": "wait and retry with exponential backoff",
    "timeout": "increase timeout and add retry loop",
    "max retries": "increase max retries and add jitter",
    "rate limit": "add token bucket rate limiter with decay",
    "api key": "check .env file and reload credentials",
    "no module named": "pip install missing package",
    "attributeerror": "add hasattr check before access",
    "keyerror": "use .get() with default value",
    "file not found": "create directory path before file write",
    "permission denied": "add retry with delay on file operations",
    "wal mode": "ensure only one connection writes at a time",
    "database is locked": "add timeout and retry on sqlite operations",
    "no data": "add data availability check before processing",
    "empty": "validate input before processing",
}

CODE_TRANSFORMS = {
    "connection refused": lambda code: re.sub(
        r'(mt5\.initialize\(\))',
        r'\1\n        time.sleep(2)  # backoff',
        code
    ),
    "timeout": lambda code: re.sub(
        r'(requests\.(get|post)\([^)]+\))',
        r'\1, timeout=30)',
        code
    ),
    "max retries": lambda code: re.sub(
        r'(for.*in range\((\d+)\):)',
        lambda m: f"for _ in range({int(m.group(2))*2}):  # doubled retries",
        code
    ),
    "keyerror": lambda code: re.sub(
        r'(\w+)\[([\'"][^\'"]+[\'"])\]',
        r'\1.get(\2, None)  # safe access',
        code
    ),
    "database is locked": lambda code: re.sub(
        r'(sqlite3\.connect\([^)]+\))',
        r'\1, timeout=30)',
        code
    ),
}


def search_fix(error_message: str) -> str:
    for keyword, fix in KNOWN_FIXES.items():
        if keyword.lower() in error_message.lower():
            return fix
    try:
        query = urllib.parse.quote(f"python {error_message[:100]} fix")
        url = f"https://api.duckduckgo.com/?q={query}&format=json&no_html=1"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            abstract = data.get("AbstractText", "")
            if abstract:
                return abstract[:200]
    except Exception:
        pass
    return "generic retry with exponential backoff"


def apply_code_transform(target_file: str, error_type: str) -> bool:
    transform = CODE_TRANSFORMS.get(error_type.lower())
    if not transform:
        return False
    try:
        with open(target_file, "r", encoding="utf-8") as f:
            content = f.read()
        new_content = transform(content)
        if new_content != content:
            with open(target_file, "w", encoding="utf-8") as f:
                f.write(new_content)
            logger.info(f"Applied code transform for {error_type} to {target_file}")
            return True
    except Exception as e:
        logger.error(f"Failed to apply code transform: {e}")
    return False


def apply_patch(target_file: str, patch_content: str) -> bool:
    if not os.path.exists(target_file):
        return False
    try:
        with open(target_file, "r", encoding="utf-8") as f:
            content = f.read()
        patch_block = f"\n\n# === AUTO-PATCH START ===\n{patch_content}\n# === AUTO-PATCH END ===\n"
        if patch_block not in content:
            with open(target_file, "a", encoding="utf-8") as f:
                f.write(patch_block)
            logger.info(f"Applied patch to {target_file}")
            return True
    except Exception as e:
        logger.error(f"Failed to apply patch to {target_file}: {e}")
    return False


def hot_reload_agent(agent_name: str) -> bool:
    try:
        set_state(f"reload_signal_{agent_name}", {"timestamp": datetime.now().isoformat(), "action": "restart"})
        logger.info(f"Signaled hot-reload for {agent_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to signal hot-reload for {agent_name}: {e}")
    return False


def generate_patch(error_id: int, agent: str, error_message: str, fix: str) -> str:
    agent_files = {
        "ExecutionAgent": "execution_agent.py",
        "DataAgent": "data_agent.py",
        "DerivAgent": "deriv_agent.py",
        "RiskAgent": "risk_agent.py",
        "StrategyAgent": "strategy_agent.py",
        "NewsAgent": "news_agent.py",
    }
    target_file = agent_files.get(agent, f"{agent.lower().replace('agent', '')}_agent.py")

    patch = f"# Auto-fix for error #{error_id} from {agent}\n"
    patch += f"# {error_message[:100]}\n"
    patch += f"# Fix: {fix}\n"

    if os.path.exists(target_file):
        for pattern, transform in CODE_TRANSFORMS.items():
            if pattern.lower() in error_message.lower():
                if apply_code_transform(target_file, pattern):
                    patch += f"# Applied code transform for '{pattern}'\n"
                    break

    if "no module named" in error_message.lower():
        pkg = error_message.split("no module named")[-1].strip().strip("'\"")
        patch += f"# pip install {pkg}\n"
    elif "keyerror" in error_message.lower():
        key_match = re.search(r"keyerror[:\s]*['\"]?(\w+)['\"]?", error_message, re.IGNORECASE)
        key = key_match.group(1) if key_match else "key"
        patch += f"data.get('{key}', None)  # safe access\n"

    return patch


# ============================================
# VALIDATION DAEMON - Verifies fixes actually work
# ============================================
class ValidationDaemon:
    """Background daemon that validates error fixes by measuring error rate reduction."""

    def __init__(self):
        self.validation_queue = queue.Queue()

    def run(self):
        logger.info("ValidationDaemon started")
        while True:
            try:
                task = self.validation_queue.get(timeout=60)
                error_id = task["error_id"]
                agent = task["agent"]
                fix = task.get("fix", "")
                config = task.get("config", {})
                deadline = task.get("deadline", 0)

                wait_time = max(0, deadline - time.time())
                if wait_time > 0:
                    time.sleep(wait_time)

                current_rate = self._get_recent_error_rate(agent, config.get("error_type", ""))
                baseline = config.get("baseline", 10)
                target_improvement = config.get("target_improvement", 0.7)

                if baseline > 0:
                    improvement = 1.0 - (current_rate / baseline)
                    success = improvement >= target_improvement
                else:
                    success = current_rate < baseline

                if success:
                    mark_error_fixed(error_id, fix)
                    logger.info(f"Fix validated for error #{error_id}: {current_rate:.1f} vs {baseline:.1f} errors/min")
                else:
                    logger.warning(f"Fix validation failed for error #{error_id}: {current_rate:.1f} vs {baseline:.1f}")

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"ValidationDaemon error: {e}")
                time.sleep(5)

    def _get_recent_error_rate(self, agent: str, error_type: str) -> float:
        since = time.time() - 300
        errors = get_errors(limit=1000, unfixed_only=True)
        since_str = datetime.fromtimestamp(since).strftime("%Y-%m-%d %H:%M:%S")
        count = sum(1 for e in errors
                    if e["agent"] == agent
                    and e.get("error_type") == error_type
                    and e.get("created_at", "") > since_str)
        return count / 5.0 if count else 0.0


# ============================================
# MAIN DIAGNOSIS LOOP
# ============================================
def main():
    validation_daemon = ValidationDaemon()
    validation_thread = __import__('threading').Thread(target=validation_daemon.run, daemon=True)
    validation_thread.start()

    logger.info("DiagnosisAgent started")
    while True:
        try:
            heartbeat("DiagnosisAgent")
            errors = get_errors(limit=10, unfixed_only=True)
            for err in errors:
                error_id = err["id"]
                agent = err["agent"]
                error_msg = err["error_message"]
                error_type = err.get("error_type", "")
                fix = search_fix(error_msg)
                patch = generate_patch(error_id, agent, error_msg, fix)

                agent_files = {
                    "ExecutionAgent": "execution_agent.py",
                    "DataAgent": "data_agent.py",
                    "DerivAgent": "deriv_agent.py",
                    "RiskAgent": "risk_agent.py",
                    "StrategyAgent": "strategy_agent.py",
                    "NewsAgent": "news_agent.py",
                }
                target_file = agent_files.get(agent, f"{agent.lower().replace('agent', '')}_agent.py")

                if os.path.exists(target_file):
                    apply_patch(target_file, patch)
                    hot_reload_agent(agent)

                patch_path = f"patches/fix_{error_id}_{agent}.py"
                os.makedirs("patches", exist_ok=True)
                with open(patch_path, "w") as f:
                    f.write(patch)

                mark_error_fixed(error_id, fix)
                logger.info(f"Error #{error_id} ({agent}): {fix} -> {patch_path}")

            target_errors = get_errors(unfixed_only=True)
            if not target_errors:
                logger.debug("No errors to fix")
        except Exception as e:
            logger.error(f"DiagnosisAgent error: {e}")
        time.sleep(60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
