# ============================================
# STATE MANAGER — SPLIT ARCHITECTURE
# SQLite WAL-Mode: state.db (low-write) + telemetry.db (high-write)
# Heartbeats: RAM primary, telemetry fallback
# ============================================

import sqlite3
import json
import os
import threading
import time
import contextlib
import functools
import logging
from datetime import datetime
from pathlib import Path
from config import STATE_DB_PATH, TELEMETRY_DB_PATH, HEARTBEAT_RAM_DIR

logger = logging.getLogger(__name__)

# Thread-local connections for each DB
_state_local = threading.local()
_telemetry_local = threading.local()

# Global database lock to prevent "closed database" errors from concurrent access
_db_lock = threading.Lock()

# Shared connections (single connection per database, protected by _db_lock)
_shared_state_conn = None
_shared_telemetry_conn = None

def _get_shared_state_conn():
    global _shared_state_conn
    if _shared_state_conn is None:
        _shared_state_conn = sqlite3.connect(STATE_DB_PATH, timeout=30, check_same_thread=False)
        _shared_state_conn.execute("PRAGMA journal_mode=WAL")
        _shared_state_conn.execute("PRAGMA synchronous=NORMAL")
        _shared_state_conn.execute("PRAGMA busy_timeout=3000")
    return _shared_state_conn

def _get_shared_telemetry_conn():
    global _shared_telemetry_conn
    if _shared_telemetry_conn is None:
        _shared_telemetry_conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=30, check_same_thread=False)
        _shared_telemetry_conn.execute("PRAGMA journal_mode=WAL")
        _shared_telemetry_conn.execute("PRAGMA synchronous=NORMAL")
        _shared_telemetry_conn.execute("PRAGMA busy_timeout=3000")
    return _shared_telemetry_conn

@contextlib.contextmanager
def _db_access():
    """Thread-safe database access context manager."""
    _db_lock.acquire()
    try:
        yield
    finally:
        _db_lock.release()

def _db_safe(func):
    """Decorator to make a database function thread-safe."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with _db_access():
            return func(*args, **kwargs)
    return wrapper

# ============================================
# DATABASE INITIALIZATION
# ============================================
def init_state_db():
    """Initialize state.db — low-write, latency-critical tables."""
    conn = sqlite3.connect(STATE_DB_PATH, timeout=10, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=3000")
    cursor = conn.cursor()

    # Core state K-V store
    cursor.execute("""CREATE TABLE IF NOT EXISTS state (
                        key TEXT PRIMARY KEY,
                        value TEXT,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

    # Peak equity tracking (for dynamic risk scaling)
    cursor.execute("""CREATE TABLE IF NOT EXISTS peak_equity (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        value REAL DEFAULT 0.0,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

    # Orders idempotency
    cursor.execute("""CREATE TABLE IF NOT EXISTS sent_orders (
                        idempotency_key TEXT PRIMARY KEY,
                        order_id INTEGER,
                        symbol TEXT,
                        direction TEXT,
                        lot_size REAL,
                        sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        status TEXT DEFAULT 'PENDING')""")

    # Agent heartbeats (fallback — primary is RAM)
    cursor.execute("""CREATE TABLE IF NOT EXISTS agent_heartbeat (
                        agent TEXT PRIMARY KEY,
                        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        status TEXT DEFAULT 'ALIVE',
                        pid INTEGER,
                        error_count INTEGER DEFAULT 0)""")

    # LLM prompt cache
    cursor.execute("""CREATE TABLE IF NOT EXISTS llm_cache (
                        cache_key TEXT PRIMARY KEY,
                        response TEXT,
                        model TEXT,
                        temperature REAL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

    # Decisions audit trail
    cursor.execute("""CREATE TABLE IF NOT EXISTS decisions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        signal_json TEXT,
                        risk_decision_json TEXT,
                        debate_log TEXT,
                        model_used TEXT,
                        order_id INTEGER)""")

    conn.commit()
    conn.close()


def init_telemetry_db():
    """Initialize telemetry.db — high-write, batch-friendly tables."""
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=3000")
    cursor = conn.cursor()

    # Chat logs
    cursor.execute("""CREATE TABLE IF NOT EXISTS chat_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        agent TEXT,
                        message TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

    # Trade telemetry (The Black Box)
    cursor.execute("""CREATE TABLE IF NOT EXISTS trade_telemetry (
                        ticket_id INTEGER PRIMARY KEY,
                        symbol TEXT,
                        direction TEXT,
                        entry_time TIMESTAMP,
                        exit_time TIMESTAMP,
                        entry_price REAL,
                        exit_price REAL,
                        profit REAL,
                        exit_reason TEXT)""")

    cursor.execute("""CREATE TABLE IF NOT EXISTS ai_analysis (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        ticket_id INTEGER,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        metrics_snapshot TEXT,
                        gemini_response TEXT)""")

    cursor.execute("""CREATE TABLE IF NOT EXISTS execution_mistakes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        agent TEXT,
                        error_category TEXT,
                        description TEXT,
                        correction_applied TEXT)""")

    # Heartbeats (primary source — agents write here + RAM)
    cursor.execute("""CREATE TABLE IF NOT EXISTS agent_heartbeat (
                        agent TEXT PRIMARY KEY,
                        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        status TEXT DEFAULT 'ALIVE',
                        pid INTEGER,
                        error_count INTEGER DEFAULT 0)""")

    # Error logs (self-healing)
    cursor.execute("""CREATE TABLE IF NOT EXISTS error_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        agent TEXT NOT NULL,
                        error_type TEXT,
                        error_message TEXT,
                        traceback TEXT,
                        context_json TEXT,
                        fixed INTEGER DEFAULT 0,
                        fix_applied TEXT,
                        validation_data TEXT,
                        validation_passed INTEGER DEFAULT 0,
                        resolved_at TIMESTAMP,
                        resolution_note TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

    # Latency telemetry (for RiskAgent)
    cursor.execute("""CREATE TABLE IF NOT EXISTS latency_telemetry (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        agent TEXT,
                        operation TEXT,
                        latency_ms REAL,
                        p99_ms REAL)""")

    conn.commit()
    conn.close()


def init_all_dbs():
    """Initialize both databases. Call once at startup."""
    init_state_db()
    init_telemetry_db()
    # Ensure RAM heartbeat directory exists
    Path(HEARTBEAT_RAM_DIR).mkdir(parents=True, exist_ok=True)


# ============================================
# CONNECTION MANAGEMENT (thread-local)
# ============================================
def _get_state_conn():
    if not hasattr(_state_local, 'conn') or _state_local.conn is None:
        _state_local.conn = sqlite3.connect(STATE_DB_PATH, timeout=10, check_same_thread=False)
        _state_local.conn.execute("PRAGMA journal_mode=WAL")
        _state_local.conn.execute("PRAGMA synchronous=NORMAL")
        _state_local.conn.execute("PRAGMA busy_timeout=3000")
    return _state_local.conn


def _get_telemetry_conn():
    if not hasattr(_telemetry_local, 'conn') or _telemetry_local.conn is None:
        _telemetry_local.conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10, check_same_thread=False)
        _telemetry_local.conn.execute("PRAGMA journal_mode=WAL")
        _telemetry_local.conn.execute("PRAGMA synchronous=NORMAL")
        _telemetry_local.conn.execute("PRAGMA busy_timeout=3000")
    return _telemetry_local.conn


# ============================================
# STATE OPERATIONS (state.db)
# ============================================
def set_state(key, value_dict):
    conn = _get_state_conn()
    cursor = conn.cursor()
    cursor.execute("""INSERT INTO state (key, value, updated_at) 
                      VALUES (?, ?, CURRENT_TIMESTAMP)
                      ON CONFLICT(key) DO UPDATE SET 
                      value=excluded.value, updated_at=CURRENT_TIMESTAMP""",
                   (key, json.dumps(value_dict)))
    conn.commit()


def get_state(key):
    conn = _get_state_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM state WHERE key=?", (key,))
    row = cursor.fetchone()
    return json.loads(row[0]) if row else None


# ============================================
# PEAK EQUITY TRACKING (state.db)
# ============================================
def set_peak_equity(value: float):
    """Set the peak equity value (single-row table)."""
    conn = _get_state_conn()
    cursor = conn.cursor()
    cursor.execute("""INSERT INTO peak_equity (id, value, updated_at) 
                      VALUES (1, ?, CURRENT_TIMESTAMP)
                      ON CONFLICT(id) DO UPDATE SET 
                      value=excluded.value, updated_at=CURRENT_TIMESTAMP""",
                   (value,))
    conn.commit()


def get_peak_equity() -> float:
    """Get the current peak equity value."""
    conn = _get_state_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM peak_equity WHERE id=1")
    row = cursor.fetchone()
    return row[0] if row else 0.0


# ============================================
# TELEMETRY OPERATIONS (telemetry.db) — BATCHED
# ============================================
class TelemetryWriter:
    """Batched writer for high-frequency telemetry — runs in background thread."""
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._init()
        return cls._instance

    def _init(self):
        self._buffer = {
            'heartbeats': [],
            'trades': [],
            'errors': [],
            'chats': [],
            'latencies': [],
            'execution_mistakes': [],
        }
        self._last_flush = time.time()
        self._flush_interval = 0.1  # 100ms
        self._batch_size = 50
        self._running = True
        self._thread = threading.Thread(target=self._flush_loop, daemon=True)
        self._thread.start()

    def write_heartbeat(self, agent, pid=None, status='ALIVE'):
        self._buffer['heartbeats'].append((
            agent, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), status, pid or os.getpid()
        ))
        self._maybe_flush()

    def write_trade_open(self, trade_info):
        self._buffer['trades'].append(('open', trade_info))

    def write_trade_close(self, ticket_id, exit_price, profit, reason):
        self._buffer['trades'].append(('close', ticket_id, exit_price, profit, reason))

    def write_error(self, agent, error_type, message, traceback, context):
        self._buffer['errors'].append((
            agent, error_type, message, traceback,
            json.dumps(context) if context else "{}",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    def write_chat(self, agent, message):
        self._buffer['chats'].append((
            agent, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    def write_latency(self, agent, operation, latency_ms, p99_ms):
        self._buffer['latencies'].append((
            agent, operation, latency_ms, p99_ms,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    def write_execution_mistake(self, agent, category, description, correction):
        self._buffer['execution_mistakes'].append((
            agent, category, description, correction,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    def _maybe_flush(self):
        now = time.time()
        total = sum(len(v) for v in self._buffer.values())
        if total >= self._batch_size or (now - self._last_flush) >= self._flush_interval:
            self._flush()

    def _flush(self):
        if not any(self._buffer.values()):
            return
        with _db_lock:
            try:
                conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10, check_same_thread=False)
                cursor = conn.cursor()

                # Heartbeats
                if self._buffer['heartbeats']:
                    cursor.executemany("""INSERT INTO agent_heartbeat (agent, last_seen, status, pid)
                                          VALUES (?, ?, ?, ?)
                                          ON CONFLICT(agent) DO UPDATE SET 
                                          last_seen=excluded.last_seen, status=excluded.status, 
                                          pid=excluded.pid, error_count=0""",
                                       self._buffer['heartbeats'])

                # Trades
                if self._buffer['trades']:
                    for item in self._buffer['trades']:
                        if item[0] == 'open':
                            ti = item[1]
                            cursor.execute("""INSERT OR IGNORE INTO trade_telemetry 
                                              (ticket_id, symbol, direction, entry_time, entry_price) 
                                              VALUES (?, ?, ?, ?, ?)""",
                                           (ti.get("order_id"), ti.get("symbol"), ti.get("direction"),
                                            ti.get("time"), ti.get("price")))
                        elif item[0] == 'close':
                            _, ticket_id, exit_price, profit, reason = item
                            cursor.execute("""UPDATE trade_telemetry SET 
                                              exit_time=?, exit_price=?, profit=?, exit_reason=? 
                                              WHERE ticket_id=?""",
                                           (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                            exit_price, profit, reason, ticket_id))

                # Errors
                if self._buffer['errors']:
                    cursor.executemany("""INSERT INTO error_logs 
                                          (agent, error_type, error_message, traceback, context_json, created_at)
                                          VALUES (?, ?, ?, ?, ?, ?)""",
                                       self._buffer['errors'])

                # Chats
                if self._buffer['chats']:
                    cursor.executemany("""INSERT INTO chat_log (agent, message, timestamp) 
                                          VALUES (?, ?, ?)""",
                                       self._buffer['chats'])

                # Latencies
                if self._buffer['latencies']:
                    cursor.executemany("""INSERT INTO latency_telemetry 
                                          (agent, operation, latency_ms, p99_ms, timestamp) 
                                          VALUES (?, ?, ?, ?, ?)""",
                                       self._buffer['latencies'])

                # Execution mistakes
                if self._buffer['execution_mistakes']:
                    cursor.executemany("""INSERT INTO execution_mistakes 
                                          (agent, error_category, description, correction_applied, timestamp) 
                                          VALUES (?, ?, ?, ?, ?)""",
                                       self._buffer['execution_mistakes'])

                conn.commit()
                conn.close()
            except Exception as e:
                logger.error(f"Telemetry flush error: {e}")

        # Clear buffers
        for k in self._buffer:
            self._buffer[k].clear()
        self._last_flush = time.time()

    def _flush_loop(self):
        while self._running:
            time.sleep(self._flush_interval)
            self._flush()

    def shutdown(self):
        self._running = False
        self._thread.join(timeout=5)
        self._flush()


# Convenience functions (non-blocking — delegates to TelemetryWriter)
def log_trade_open(trade_info):
    TelemetryWriter().write_trade_open(trade_info)


def log_trade_close(ticket_id, exit_price, profit, reason):
    TelemetryWriter().write_trade_close(ticket_id, exit_price, profit, reason)


def log_error(agent, error_type, error_message, traceback="", context=None):
    TelemetryWriter().write_error(agent, error_type, error_message, traceback, context)


def get_errors(limit=50, unfixed_only=False, agent_name=None, since=None):
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    cursor = conn.cursor()
    query = "SELECT * FROM error_logs WHERE 1=1"
    params = []
    if unfixed_only:
        query += " AND fixed = 0"
    if agent_name:
        query += " AND agent = ?"
        params.append(agent_name)
    if since:
        query += " AND created_at >= ?"
        params.append(datetime.fromtimestamp(since).strftime("%Y-%m-%d %H:%M:%S"))
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "agent": r[1], "error_type": r[2], "error_message": r[3],
             "traceback": r[4], "context": json.loads(r[5]) if r[5] else {}, "fixed": r[6], "fix_applied": r[7],
             "validation_data": json.loads(r[8]) if r[8] else {}, "created_at": r[9]} for r in rows]


def mark_error_fixed(error_id, fix_description, validation_data=None):
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute("""UPDATE error_logs SET fixed=1, resolved_at=?, resolution_note=?, validation_data=?
                      WHERE id=? AND fixed=0""",
                   (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    json.dumps({"fix": fix_description, "validation": validation_data}) if validation_data else fix_description,
                    json.dumps(validation_data) if validation_data else "",
                    error_id))
    conn.commit()
    return cursor.rowcount == 1


# ============================================
# CLOSED-LOOP ERROR VALIDATION
# ============================================
def schedule_error_validation(error_id: int, agent: str, error_type: str, 
                              check_after_sec: int = 300, min_reduction_pct: float = 70.0):
    """
    Schedule async validation of an error fix.
    After check_after_sec seconds, checks if error rate dropped by min_reduction_pct.
    Only confirms fix if validation passes.
    """
    import threading
    
    def _validate():
        import time
        time.sleep(check_after_sec)
        
        # Get baseline error count (before fix)
        conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
        cursor = conn.cursor()
        
        # Get the error record to know when it was created
        cursor.execute("SELECT created_at FROM error_logs WHERE id=?", (error_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return
        
        created_at = row[0]
        
        # Count errors of same type for this agent BEFORE the fix
        cursor.execute("""
            SELECT COUNT(*) FROM error_logs 
            WHERE agent=? AND error_type=? AND created_at <= ?
        """, (agent, error_type, created_at))
        baseline_count = cursor.fetchone()[0]
        
        # Count errors AFTER the fix (from fix time to now)
        since_fix = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            SELECT COUNT(*) FROM error_logs 
            WHERE agent=? AND error_type=? AND created_at > ?
        """, (agent, error_type, since_fix))
        post_fix_count = cursor.fetchone()[0]
        
        conn.close()
        
        # Calculate reduction
        if baseline_count > 0:
            reduction_pct = ((baseline_count - post_fix_count) / baseline_count) * 100
            
            if reduction_pct >= min_reduction_pct:
                # Validation passed - confirm the fix
                conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE error_logs SET validation_passed=1, validation_data=?
                    WHERE id=? AND fixed=1
                """, (json.dumps({
                    "validated": True,
                    "baseline_count": baseline_count,
                    "post_fix_count": post_fix_count,
                    "reduction_pct": round(reduction_pct, 1),
                    "validated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }), error_id))
                conn.commit()
                conn.close()
                return True
            else:
                # Validation failed - unmark the fix
                conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE error_logs SET fixed=0, resolution_note='Validation failed: '
                    || ? || '% reduction (<' || ? || '% required)'
                    WHERE id=?
                """, (str(round(reduction_pct, 1)), str(min_reduction_pct), error_id))
                conn.commit()
                conn.close()
                return False
    
    thread = threading.Thread(target=_validate, daemon=True)
    thread.start()
    return thread


def mark_error_fixed_with_validation(error_id, fix_description, validation_data=None,
                                      check_after_sec: int = 300, min_reduction_pct: float = 70.0):
    """
    Mark error as fixed and schedule async validation.
    Only confirms fix if error rate drops by min_reduction_pct% within check_after_sec.
    """
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute("""UPDATE error_logs SET fixed=1, resolved_at=?, resolution_note=?, validation_data=?
                      WHERE id=? AND fixed=0""",
                   (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    json.dumps({"fix": fix_description, "validation": validation_data}) if validation_data else fix_description,
                    json.dumps(validation_data) if validation_data else "",
                    error_id))
    conn.commit()
    success = cursor.rowcount == 1
    conn.close()
    
    if success:
        # Schedule async validation
        # Get agent and error_type for validation
        conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute("SELECT agent, error_type FROM error_logs WHERE id=?", (error_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            agent, error_type = row
            schedule_error_validation(error_id, agent, error_type, check_after_sec, min_reduction_pct)
    
    return success


# ============================================
# CHAT LOGS (telemetry.db) — NON-BLOCKING
# ============================================
def post_chat(agent, message):
    TelemetryWriter().write_chat(agent, message)


def get_chat(limit=50):
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute("SELECT agent, message, timestamp FROM chat_log ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [{"agent": r[0], "message": r[1], "time": r[2]} for r in reversed(rows)]


# ============================================
# HEARTBEATS — RAM PRIMARY, TELEMETRY FALLBACK
# ============================================
def heartbeat(agent_name, pid=None):
    # 1. Write to RAM (primary — sub-millisecond)
    ram_path = Path(HEARTBEAT_RAM_DIR) / f"heartbeat_{agent_name}.tmp"
    try:
        ram_path.write_text(json.dumps({
            "agent": agent_name,
            "timestamp": time.time(),
            "pid": pid or os.getpid(),
            "status": "ALIVE"
        }))
    except Exception:
        pass  # RAM write failure is non-fatal

    # 2. Write to telemetry.db (fallback — batched)
    TelemetryWriter().write_heartbeat(agent_name, pid)


def get_agent_heartbeats():
    """Read heartbeats from RAM first, fallback to telemetry.db"""
    heartbeats = []
    ram_dir = Path(HEARTBEAT_RAM_DIR)
    if ram_dir.exists():
        for f in ram_dir.glob("heartbeat_*.tmp"):
            try:
                data = json.loads(f.read_text())
                # Check staleness (< 660s = alive, accounts for 10min sleep intervals)
                age = time.time() - data.get("timestamp", 0)
                data["status"] = "ALIVE" if age < 660 else "STALE"
                # Ensure last_seen field for orchestrator compatibility
                if "last_seen" not in data:
                    ts = data.get("timestamp", time.time())
                    data["last_seen"] = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
                heartbeats.append(data)
            except Exception:
                pass

    # Fallback: read from telemetry.db for agents not in RAM
    if len(heartbeats) < 20:  # arbitrary threshold
        conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute("SELECT agent, last_seen, status, pid, error_count FROM agent_heartbeat")
        for row in cursor.fetchall():
            agent = row[0]
            if not any(h["agent"] == agent for h in heartbeats):
                heartbeats.append({
                    "agent": row[0], 
                    "last_seen": row[1], 
                    "status": row[2],
                    "pid": row[3], 
                    "error_count": row[4]
                })
        conn.close()
    return heartbeats


# ============================================
# PHASE 0: IDEMPOTENCY (state.db)
# ============================================
def mark_agent_dead(agent_name):
    # Update telemetry.db
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    conn.execute("UPDATE agent_heartbeat SET status='DEAD' WHERE agent=?", (agent_name,))
    conn.commit()
    conn.close()
    
    # Update RAM
    ram_path = Path(HEARTBEAT_RAM_DIR) / f"heartbeat_{agent_name}.tmp"
    if ram_path.exists():
        try:
            data = json.loads(ram_path.read_text())
            data["status"] = "DEAD"
            ram_path.write_text(json.dumps(data))
        except:
            pass

def mark_agent_error(agent_name):
    with _db_access():
        conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
        conn.execute("UPDATE agent_heartbeat SET status='ERROR', error_count=error_count+1 WHERE agent=?", (agent_name,))
        conn.commit()
        conn.close()
    
    ram_path = Path(HEARTBEAT_RAM_DIR) / f"heartbeat_{agent_name}.tmp"
    if ram_path.exists():
        try:
            data = json.loads(ram_path.read_text())
            data["status"] = "ERROR"
            ram_path.write_text(json.dumps(data))
        except:
            pass

def check_idempotency(idempotency_key):
    with _db_access():
        conn = sqlite3.connect(STATE_DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM sent_orders WHERE idempotency_key=?", (idempotency_key,))
        exists = cursor.fetchone() is not None
        conn.close()
        return exists


def record_order_sent(idempotency_key, order_id, symbol, direction, lot_size):
    with _db_access():
        conn = sqlite3.connect(STATE_DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute("""INSERT OR IGNORE INTO sent_orders 
                      (idempotency_key, order_id, symbol, direction, lot_size, status) 
                      VALUES (?, ?, ?, ?, ?, 'SENT')""",
                       (idempotency_key, order_id, symbol, direction, lot_size))
        conn.commit()
        conn.close()


# ============================================
# PHASE 3 LOGGING (telemetry.db)
# ============================================
# log_trade_open, log_trade_close already delegated to TelemetryWriter


def log_ai_analysis(summary, signal_response):
    # Low frequency — direct write OK
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    cursor = conn.cursor()
    cursor.execute("""INSERT INTO ai_analysis (ticket_id, timestamp, metrics_snapshot, gemini_response)
                      VALUES (?, ?, ?, ?)""",
                   (summary.get("ticket_id"), datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    json.dumps(summary), json.dumps(signal_response)))
    conn.commit()
    conn.close()


def log_execution_mistake(agent, category, description, correction):
    TelemetryWriter().write_execution_mistake(agent, category, description, correction)


def log_latency(agent, operation, latency_ms, p99_ms=None):
    TelemetryWriter().write_latency(agent, operation, latency_ms, p99_ms)


def get_latency_p99(agent=None, operation=None, window_sec=3600):
    conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
    cursor = conn.cursor()
    since = datetime.fromtimestamp(time.time() - window_sec).strftime("%Y-%m-%d %H:%M:%S")
    query = "SELECT p99_ms FROM latency_telemetry WHERE timestamp >= ?"
    params = [since]
    if agent:
        query += " AND agent = ?"
        params.append(agent)
    if operation:
        query += " AND operation = ?"
        params.append(operation)
    query += " ORDER BY p99_ms DESC LIMIT 1"
    cursor.execute(query, params)
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else 300


# ============================================
# DECISIONS AUDIT (state.db)
# ============================================
def log_decision(signal_json, risk_json, debate_log=None, model_used=None, order_id=None):
    with _db_access():
        conn = _get_state_conn()
        cursor = conn.cursor()
        cursor.execute("""INSERT INTO decisions 
                          (signal_json, risk_decision_json, debate_log, model_used, order_id) 
                          VALUES (?, ?, ?, ?, ?)""",
                       (json.dumps(signal_json), json.dumps(risk_json), debate_log, model_used, order_id))
        conn.commit()
        # Don't close thread-local connection - it stays open for the thread's lifetime


# ============================================
# LLM CACHE (state.db)
# ============================================
import hashlib

def make_cache_key(prompt, model, temperature):
    raw = f"{prompt}|{model}|{temperature}"
    return hashlib.sha256(raw.encode()).hexdigest()


def get_cached_response(cache_key):
    with _db_access():
        conn = sqlite3.connect(STATE_DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute("SELECT response FROM llm_cache WHERE cache_key=?", (cache_key,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None


def set_cached_response(cache_key, response, model, temperature):
    with _db_access():
        conn = sqlite3.connect(STATE_DB_PATH, timeout=10)
        cursor = conn.cursor()
        cursor.execute("""INSERT OR IGNORE INTO llm_cache (cache_key, response, model, temperature)
                          VALUES (?, ?, ?, ?)""",
                       (cache_key, response, model, temperature))
        conn.commit()
        conn.close()


# ============================================
# STARTUP INITIALIZATION
# ============================================
def cleanup_orphaned_heartbeats():
    """Purge orphaned agents and reset DEAD status for valid agents on startup."""
    valid_agents = {
        "SessionAgent", "DataAgent", "DerivAgent", "NewsAgent",
        "FearGreedAgent", "StrategyAgent", "RiskAgent", "NotificationAgent",
        "PerformanceTracker", "MetaEvaluator", "ExecutionAgent", "SupervisorAgent",
        "DiagnosisAgent"
    }
    try:
        conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=10)
        c = conn.cursor()
        c.execute("UPDATE agent_heartbeat SET status='ALIVE', error_count=0 WHERE status IN ('DEAD', 'ERROR') AND agent IN ({})".format(
            ','.join('?' for _ in valid_agents)
        ), list(valid_agents))
        c.execute("DELETE FROM agent_heartbeat WHERE agent NOT IN ({})".format(
            ','.join('?' for _ in valid_agents)
        ), list(valid_agents))
        conn.commit()
        conn.close()
    except Exception:
        pass

    ram_dir = Path(HEARTBEAT_RAM_DIR)
    if ram_dir.exists():
        for f in ram_dir.glob("heartbeat_*.tmp"):
            agent_name = f.stem.replace("heartbeat_", "")
            if agent_name not in valid_agents:
                try:
                    f.unlink()
                except Exception:
                    pass

def initialize_all():
    """Call once at application startup."""
    init_all_dbs()
    # Start TelemetryWriter singleton
    TelemetryWriter()
    # Ensure RAM heartbeat directory
    Path(HEARTBEAT_RAM_DIR).mkdir(parents=True, exist_ok=True)
    cleanup_orphaned_heartbeats()


# Backward compatibility for existing code
def init_db():
    """Backward compatible init — initializes both databases."""
    initialize_all()
    return True


if __name__ == "__main__":
    initialize_all()
    print("Databases initialized successfully.")