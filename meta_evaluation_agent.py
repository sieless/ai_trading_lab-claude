# ============================================
# META-EVALUATION AGENT - PHASE 4
# Self-Reflecting Autonomous Chief Risk Officer
# ============================================

import sqlite3
import json
import time
from datetime import datetime
from google import genai
from pydantic import BaseModel
from config import GEMINI_API_KEY, CHAT_LOG
from filelock import FileLock

client = genai.Client(api_key=GEMINI_API_KEY)
DB_PATH = "agi_state.db"

# Pydantic Output Definitions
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
        print(f"Error reading telemetry: {e}")
        return [], []

def evaluate_blackbox(trades, mistakes):
    # Condense trade data for LLM
    trade_text = ""
    for t in trades:
        # t: ticket_id, symbol, direction, entry_time, exit_time, entry_price, exit_price, profit, exit_reason
        profit = t[7]
        reason = t[8]
        trade_text += f"{t[1]} {t[2]} | Profit: {profit} | Exit: {reason}\n"
        
    mistake_text = ""
    for m in mistakes:
        # m: id, timestamp, agent, error_category, description, correction_applied
        mistake_text += f"{m[3]} by {m[2]}: {m[4]} -> {m[5]}\n"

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

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": MetaReflection,
            },
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"Gemini evaluation failed: {e}")
        return None

def post_to_chat(message):
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "r") as f:
                chat = json.load(f)
        
        chat.append({
            "agent": "MetaEvaluator",
            "message": message,
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        chat = chat[-50:]
        
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "w") as f:
                json.dump(chat, f, indent=2)
    except Exception as e:
        pass

def save_reflection(data):
    try:
        with open("self_reflection.json", "w") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Failed to save reflection: {e}")

def run():
    print("=" * 55)
    print("META-EVALUATION AGENT - PHASE 4")
    print("System Rules Self-Modification: Active")
    print("=" * 55)
    
    while True:
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Connecting to Black Box SQLite DB...")
            trades, mistakes = get_telemetry()
            
            if not trades and not mistakes:
                print("  No telemetry data to analyze yet.")
                time.sleep(120)
                continue
                
            print(f"  Aggregated {len(trades)} trades and {len(mistakes)} mistakes.")
            print(f"  Sending to Gemini 2.5 Flash for Structural Analysis...")
            
            reflection = evaluate_blackbox(trades, mistakes)
            
            if reflection:
                save_reflection(reflection)
                print("  [SUCCESS] Self-Reflection complete. Database rules dynamically overridden.")
                post_to_chat("Ran deep historical analysis. Dynamic overrides generated and stored in self_reflection.json.")
            else:
                print("  [FAILED] Gemini could not generate valid structural rules.")
                
            # Perform this heavy AI systemic evaluation every 5 minutes
            time.sleep(300)
            
        except KeyboardInterrupt:
            print("\nMeta-Evaluation Agent stopped.")
            break
        except Exception as e:
            print(f"Error in evaluator: {e}")
            time.sleep(60)

if __name__ == "__main__":
    run()
