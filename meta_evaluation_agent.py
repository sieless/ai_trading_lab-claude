# ============================================
# META-EVALUATION AGENT - V2 (NVIDIA NIM)
# Self-Reflecting Autonomous Chief Risk Officer
# Analyzes SQLite telemetry, adjusts system rules
# Falls back to statistical analysis when AI is down
# ============================================

import sqlite3
import json
import time
import os
from datetime import datetime
from pydantic import BaseModel
from config import CHAT_LOG
from filelock import FileLock
from ai_client import get_ai_client
from state_manager import heartbeat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("MetaEvaluator")

DB_PATH = "agi_state.db"

class SessionOverride(BaseModel):
    min_confidence: int
    lot_multiplier: float
    tp_pips: int
    sl_pips: int
    reason: str

class MetaReflection(BaseModel):
    SYDNEY: SessionOverride
    TOKYO: SessionOverride
    LONDON: SessionOverride
    NEW_YORK: SessionOverride
    LONDON_NEWYORK: SessionOverride
    WEEKEND: SessionOverride

def get_telemetry():
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM trade_telemetry ORDER BY ticket_id DESC LIMIT 20")
        trades = cursor.fetchall()

        cursor.execute("SELECT * FROM execution_mistakes ORDER BY id DESC LIMIT 10")
        mistakes = cursor.fetchall()

        conn.close()
        return trades, mistakes
    except Exception as e:
        logger.error(f"Error reading telemetry: {e}")
        return [], []

def statistical_analysis(trades, mistakes):
    if not trades:
        return generate_default_overrides("No trades yet - using defaults")

    profits = []
    symbol_perf = {}
    for t in trades:
        profit = t[7] if t[7] is not None else 0
        profits.append(profit)
        sym = t[1]
        if sym not in symbol_perf:
            symbol_perf[sym] = {"trades": 0, "profit": 0}
        symbol_perf[sym]["trades"] += 1
        symbol_perf[sym]["profit"] += profit

    win_rate = sum(1 for p in profits if p > 0) / len(profits) * 100 if profits else 50

    overrides = {}
    sessions = ["SYDNEY", "TOKYO", "LONDON", "NEW_YORK", "LONDON_NEWYORK", "WEEKEND"]

    for sess in sessions:
        if win_rate < 40:
            overrides[sess] = {
                "min_confidence": 80, "lot_multiplier": 0.5,
                "tp_pips": 20, "sl_pips": 15,
                "reason": f"Statistical override: Win rate {win_rate:.1f}% below 40% threshold"
            }
        elif win_rate > 70:
            overrides[sess] = {
                "min_confidence": 60, "lot_multiplier": 1.2,
                "tp_pips": 30, "sl_pips": 10,
                "reason": f"Statistical override: Strong win rate {win_rate:.1f}%, increasing exposure"
            }
        else:
            overrides[sess] = {
                "min_confidence": 70, "lot_multiplier": 1.0,
                "tp_pips": 25, "sl_pips": 12,
                "reason": f"Win rate {win_rate:.1f}% within normal range"
            }

    return overrides

def generate_default_overrides(reason="No historical data"):
    sessions = ["SYDNEY", "TOKYO", "LONDON", "NEW_YORK", "LONDON_NEWYORK", "WEEKEND"]
    return {s: {
        "min_confidence": 70, "lot_multiplier": 1.0,
        "tp_pips": 25, "sl_pips": 12,
        "reason": reason
    } for s in sessions}

def evaluate_with_ai(trades, mistakes):
    trade_text = ""
    for t in trades:
        profit = t[7] if t[7] is not None else 0
        reason = t[8] if len(t) > 8 and t[8] else "unknown"
        trade_text += f"{t[1]} {t[2]} | Profit: {profit} | Exit: {reason}\n"

    mistake_text = ""
    for m in mistakes:
        mistake_text += f"{m[3]} by {m[2]}: {m[4]} -> {m[5] if len(m) > 5 else 'N/A'}\n"

    prompt = f"""You are the Chief Risk Officer for an Autonomous Trading Lab.
Your job is to read the recent empirical trading data and adjust the core system rules.

RECENT TRADES (PnL):
{trade_text if trade_text else 'No recent trades.'}

RECENT SYSTEM MISTAKES (Errors/Slippage):
{mistake_text if mistake_text else 'No recent errors.'}

INSTRUCTIONS:
You must provide a JSON mapping containing rule overrides for EACH trading session.
If the system is losing money in a specific session (e.g., London), RAISE the 'min_confidence' and LOWER the 'lot_multiplier'.
If the system is highly profitable, LOWER the 'min_confidence' and RAISE the 'lot_multiplier' to compound.
If there are many slippage or broker errors, INCREASE the 'sl_pips'.

Default Baselines for reference:
min_confidence: usually 55-65
lot_multiplier: usually 1.0 (0.5 for quiet, 1.2 for aggressive)
tp_pips: usually 8-30
sl_pips: usually 4-20

Provide the full JSON configuration for ALL sessions matching the requested schema exactly."""

    ai_client = get_ai_client()
    result = ai_client.generate_structured(
        prompt=prompt,
        schema=MetaReflection,
        temperature=0.2,
        max_tokens=1024
    )

    if result is not None:
        return result.model_dump()

    return None

def post_to_chat(message):
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            try:
                with open(CHAT_LOG, "r") as f:
                    chat = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                chat = []
            chat.append({
                "agent": "MetaEvaluator",
                "message": message,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open(CHAT_LOG, "w") as f:
                json.dump(chat[-50:], f, indent=2)
    except Exception:
        logger.error("Failed to post to chat")

def save_reflection(data):
    try:
        with open("self_reflection.json", "w") as f:
            json.dump(data, f, indent=4)
        logger.info(f"Reflection saved with {len(data)} session overrides")
    except Exception as e:
        logger.error(f"Failed to save reflection: {e}")

def run():
    logger.info("MetaEvaluator started")
    start_health_server("MetaEvaluator", 8090)

    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("MetaEvaluator", pid=os.getpid())
                _last_hb = now
            logger.info(f"Connecting to Black Box SQLite DB...")
            trades, mistakes = get_telemetry()

            if not trades and not mistakes:
                logger.info("No telemetry data yet. Saving default overrides.")
                reflection = statistical_analysis([], [])
                save_reflection(reflection)
                time.sleep(120)
                continue

            logger.info(f"Aggregated {len(trades)} trades and {len(mistakes)} mistakes.")

            if len(trades) < 3:
                logger.info("Too few trades for AI analysis. Using statistical method.")
                reflection = statistical_analysis(trades, mistakes)
                save_reflection(reflection)
                time.sleep(120)
                continue

            logger.info("Sending to AI for Structural Analysis...")
            reflection = evaluate_with_ai(trades, mistakes)

            if reflection:
                save_reflection(reflection)
                logger.info("[SUCCESS] AI reflection complete. System rules updated.")
                post_to_chat("Meta-Evaluation: System rules adjusted based on telemetry.")
            else:
                logger.info("[FALLBACK] AI unavailable. Using statistical analysis.")
                reflection = statistical_analysis(trades, mistakes)
                save_reflection(reflection)
                post_to_chat("Meta-Evaluation: Statistical overrides applied (AI unavailable).")

            time.sleep(300)

        except KeyboardInterrupt:
            logger.info("MetaEvaluator stopped")
            break
        except Exception as e:
            logger.error(f"Error in evaluator: {e}")
            time.sleep(60)

if __name__ == "__main__":
    run()
