# ============================================
# STATE MANAGER - PHASE 4 (PRODUCTION)
# SQLite WAL-Mode In-Memory/Disk Database
# Replaces JSON FileLocks for high-speed IPC
# ============================================

import sqlite3
import json
import os
from datetime import datetime

DB_PATH = "agi_state.db"

def init_db():
    """Initializes the SQLite database with WAL mode for concurrent multi-agent access."""
    conn = sqlite3.connect(DB_PATH)
    # WAL mode allows simultaneous readers and writers - crucial for AGI multi-agent!
    conn.execute("PRAGMA journal_mode=WAL")
    cursor = conn.cursor()
    
    # Key-Value store for overall state (signals, risk decisions, session data, news)
    cursor.execute('''CREATE TABLE IF NOT EXISTS state (
                        key TEXT PRIMARY KEY,
                        value TEXT,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
                        
    # Specialized table for chat logs to avoid race conditions on massive lists
    cursor.execute('''CREATE TABLE IF NOT EXISTS chat_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        agent TEXT,
                        message TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')

    # Phase 3: Omniscient Telemetry (The Black Box)
    cursor.execute('''CREATE TABLE IF NOT EXISTS trade_telemetry (
                        ticket_id INTEGER PRIMARY KEY,
                        symbol TEXT,
                        direction TEXT,
                        entry_time TIMESTAMP,
                        exit_time TIMESTAMP,
                        entry_price REAL,
                        exit_price REAL,
                        profit REAL,
                        exit_reason TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS ai_analysis (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        ticket_id INTEGER,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        metrics_snapshot TEXT,
                        gemini_response TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS execution_mistakes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        agent TEXT,
                        error_category TEXT,
                        description TEXT,
                        correction_applied TEXT)''')

    conn.commit()
    conn.close()

def set_state(key, value_dict):
    """Writes or updates a JSON state for a specific agent key."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO state (key, value, updated_at) 
                      VALUES (?, ?, CURRENT_TIMESTAMP)
                      ON CONFLICT(key) DO UPDATE SET 
                      value=excluded.value, updated_at=CURRENT_TIMESTAMP''',
                   (key, json.dumps(value_dict)))
    conn.commit()
    conn.close()

def get_state(key):
    """Reads the JSON state for a specific key."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM state WHERE key=?", (key,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return json.loads(row[0])
    return None

def post_chat(agent, message):
    """Appends a new message to the high-speed chat table."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO chat_log (agent, message, timestamp) 
                      VALUES (?, ?, ?)''', (agent, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def get_chat(limit=50):
    """Retrieves the most recent chat logs in chronological order."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute("SELECT agent, message, timestamp FROM chat_log ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    # Return in chronological order
    return [{"agent": r[0], "message": r[1], "time": r[2]} for r in reversed(rows)]

# ============================================
# PHASE 3 LOGGING FUNCTIONS
# ============================================
def log_trade_open(trade_info):
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''INSERT OR IGNORE INTO trade_telemetry 
                      (ticket_id, symbol, direction, entry_time, entry_price) 
                      VALUES (?, ?, ?, ?, ?)''', 
                   (trade_info.get("order_id"), trade_info.get("symbol"), trade_info.get("direction"), 
                    trade_info.get("time"), trade_info.get("price")))
    conn.commit()
    conn.close()

def log_trade_close(ticket_id, exit_price, profit, reason):
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''UPDATE trade_telemetry SET 
                      exit_time=?, exit_price=?, profit=?, exit_reason=? 
                      WHERE ticket_id=?''', 
                   (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), exit_price, profit, reason, ticket_id))
    conn.commit()
    conn.close()

def log_ai_analysis(summary, signal_response):
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO ai_analysis (metrics_snapshot, gemini_response) 
                      VALUES (?, ?)''', 
                   (json.dumps(summary), json.dumps(signal_response)))
    conn.commit()
    conn.close()

def log_execution_mistake(agent, category, description, correction):
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO execution_mistakes (agent, error_category, description, correction_applied) 
                      VALUES (?, ?, ?, ?)''', 
                   (agent, category, description, correction))
    conn.commit()
    conn.close()