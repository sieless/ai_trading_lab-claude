# ============================================
# CONFIDENCE OPTIMIZER - Self-Improving Thresholds
# Tracks win rate per strategy/session/symbol → adjusts min_confidence
# ============================================

import sqlite3
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = "agi_state.db"
OPTIMIZER_FILE = "confidence_optimizer.json"

DEFAULT_CONFIDENCE = {
    "SYDNEY": 70,
    "TOKYO": 65,
    "LONDON": 60,
    "NEW_YORK": 60,
    "LONDON_NEWYORK": 55,
    "WEEKEND": 65,
    "CLOSED": 100,
}

def get_confidence_adjustments():
    """Read current confidence adjustments from file."""
    try:
        if os.path.exists(OPTIMIZER_FILE):
            with open(OPTIMIZER_FILE, "r") as f:
                return json.load(f)
    except Exception:
        pass
    return {"adjustments": {}, "last_update": None, "trade_count": 0}

def save_confidence_adjustments(data):
    """Save confidence adjustments to file."""
    try:
        with open(OPTIMIZER_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[CONFIDENCE_OPT] Save failed: {e}")

def calculate_win_rates(days=30, min_trades=5):
    """
    Calculate win rates per session and symbol from trade_telemetry.
    Returns: {session: {symbol: {"win_rate": float, "trades": int, "profit": float}}}
    """
    if not os.path.exists(DB_PATH):
        return {}
    
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    
    query = """
        SELECT symbol, direction, profit, entry_time
        FROM trade_telemetry
        WHERE exit_time IS NOT NULL
        AND exit_time > ?
        AND profit IS NOT NULL
    """
    
    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute(query, (cutoff,))
        rows = cursor.fetchall()
        conn.close()
    except Exception as e:
        print(f"[CONFIDENCE_OPT] DB query failed: {e}")
        return {}
    
    if not rows:
        return {}
    
    stats = {}
    for symbol, direction, profit, entry_time in rows:
        try:
            entry_dt = datetime.strptime(entry_time, "%Y-%m-%d %H:%M:%S")
            # Determine session from entry time (UTC hour)
            hour_utc = entry_dt.hour
            
            # Session definitions (simplified for optimization)
            if 21 <= hour_utc or hour_utc < 6:
                session = "SYDNEY"
            elif 0 <= hour_utc < 9:
                session = "TOKYO"
            elif 8 <= hour_utc < 17:
                session = "LONDON"
            elif 13 <= hour_utc < 22:
                session = "NEW_YORK"
            else:
                session = "CLOSED"
            
            # Clean up symbol name (remove .0 suffix from MT5)
            clean_symbol = symbol.split('.')[0] if '.' in symbol else symbol
        except Exception:
            session = "UNKNOWN"
            clean_symbol = symbol
        
        key = (session, clean_symbol)
        if key not in stats:
            stats[key] = {"wins": 0, "losses": 0, "total_profit": 0.0, "trades": 0}
        
        stats[key]["trades"] += 1
        stats[key]["total_profit"] += profit or 0.0
        if (profit or 0) > 0:
            stats[key]["wins"] += 1
        else:
            stats[key]["losses"] += 1
    
    result = {}
    for (session, symbol), data in stats.items():
        if data["trades"] >= min_trades:
            win_rate = data["wins"] / data["trades"] * 100
            if session not in result:
                result[session] = {}
            result[session][symbol] = {
                "win_rate": round(win_rate, 1),
                "trades": data["trades"],
                "profit": round(data["total_profit"], 2),
                "wins": data["wins"],
                "losses": data["losses"],
            }
    
    return result

def calculate_confidence_adjustments(win_rates):
    """
    Calculate confidence adjustments based on win rates.
    Logic:
    - Win rate > 75%: decrease min_confidence by 5 (more aggressive)
    - Win rate 65-75%: keep current
    - Win rate 55-65%: increase min_confidence by 5 (more selective)
    - Win rate < 55%: increase min_confidence by 10 (much more selective)
    - Win rate < 45%: add session to avoid list (min_confidence = 95)
    """
    adjustments = {}
    
    for session, symbols in win_rates.items():
        if session not in adjustments:
            adjustments[session] = {}
        
        for symbol, data in symbols.items():
            wr = data["win_rate"]
            
            if wr > 75:
                adj = -5
            elif wr >= 65:
                adj = 0
            elif wr >= 55:
                adj = 5
            elif wr >= 45:
                adj = 10
            else:
                adj = 25  # effectively disable
            
            adjustments[session][symbol] = {
                "adjustment": adj,
                "win_rate": wr,
                "trades": data["trades"],
            }
    
    return adjustments

def apply_confidence_adjustments(base_confidence=None):
    """
    Apply adjustments to base confidence and return effective confidence per session/symbol.
    """
    if base_confidence is None:
        base_confidence = DEFAULT_CONFIDENCE.copy()
    
    adjustments_data = get_confidence_adjustments()
    adjustments = adjustments_data.get("adjustments", {})
    
    effective = {}
    for session, base_val in base_confidence.items():
        effective[session] = {}
        if session in adjustments:
            for symbol, adj_data in adjustments[session].items():
                adj = adj_data["adjustment"]
                effective[session][symbol] = max(10, min(95, base_val + adj))
        # Default for symbols not in adjustments
        effective[session]["_default"] = base_val
    
    return effective

def get_effective_confidence(session, symbol, base_confidence=None):
    """Get the effective min_confidence for a specific session/symbol."""
    effective = apply_confidence_adjustments(base_confidence)
    if session in effective:
        if symbol in effective[session]:
            return effective[session][symbol]
        default_val = effective[session].get("_default", None)
        if default_val is not None:
            return default_val
        if base_confidence:
            return base_confidence.get(session, 70)
        return 70
    return base_confidence.get(session, 70) if base_confidence else 70

def run_optimizer(days=30, min_trades=5):
    """Main optimizer function - call periodically (e.g., daily)."""
    print(f"[CONFIDENCE_OPT] Analyzing last {days} days of trades...")
    
    win_rates = calculate_win_rates(days, min_trades)
    
    if not win_rates:
        print("[CONFIDENCE_OPT] No trades found or insufficient data")
        return False
    
    adjustments = calculate_confidence_adjustments(win_rates)
    
    data = {
        "adjustments": adjustments,
        "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trade_count": sum(
            data["trades"] 
            for session in win_rates.values() 
            for data in session.values()
        ),
        "analysis_period_days": days,
    }
    
    save_confidence_adjustments(data)
    
    print(f"[CONFIDENCE_OPT] Updated confidence adjustments for {len(adjustments)} sessions")
    for session, symbols in adjustments.items():
        for symbol, adj in symbols.items():
            print(f"  {session}/{symbol}: win_rate={adj['win_rate']}% -> adj={adj['adjustment']:+d}")
    
    return True

def get_session_avoid_list():
    """Get list of (session, symbol) pairs that should be avoided (win_rate < 45%)."""
    adjustments_data = get_confidence_adjustments()
    avoid = []
    for session, symbols in adjustments_data.get("adjustments", {}).items():
        for symbol, adj in symbols.items():
            if adj["adjustment"] >= 25:
                avoid.append((session, symbol))
    return avoid

if __name__ == "__main__":
    run_optimizer()