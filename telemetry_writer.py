"""
Telemetry Writer - Batched async writer for high-frequency telemetry data.
Runs in a background thread to batch writes to telemetry.db.
"""

import sqlite3
import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from config import TELEMETRY_DB_PATH


class TelemetryWriter:
    """Batched writer for high-frequency telemetry data — runs in background thread."""
    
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
        self._maybe_flush()
    
    def write_trade_close(self, ticket_id, exit_price, profit, reason):
        self._buffer['trades'].append(('close', ticket_id, exit_price, profit, reason))
        self._maybe_flush()
    
    def write_error(self, agent, error_type, message, traceback, context):
        self._buffer['errors'].append((
            agent, error_type, message, traceback,
            json.dumps(context) if context else "{}",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        self._maybe_flush()
    
    def write_chat(self, agent, message):
        self._buffer['chats'].append((
            agent, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        self._maybe_flush()
    
    def write_latency(self, agent, operation, latency_ms, p99_ms):
        self._buffer['latencies'].append((
            agent, operation, latency_ms, p99_ms,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        self._maybe_flush()
    
    def write_execution_mistake(self, agent, category, description, correction):
        self._buffer['execution_mistakes'].append((
            agent, category, description, correction,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        self._maybe_flush()
    
    def _maybe_flush(self):
        now = time.time()
        total = sum(len(v) for v in self._buffer.values())
        if total >= self._batch_size or (now - self._last_flush) >= self._flush_interval:
            self._flush()
    
    def _flush(self):
        if not any(self._buffer.values()):
            return
        conn = sqlite3.connect("telemetry.db", timeout=10, check_same_thread=False)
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
    from state_manager import get_telemetry_db
    # Non-blocking via TelemetryWriter
    TelemetryWriter().write_error(agent, error_type, error_message, traceback, context)


def log_latency(agent, operation, latency_ms, p99_ms=None):
    TelemetryWriter().write_latency(agent, operation, latency_ms, p99_ms)


def get_latency_p99(agent=None, operation=None, window_sec=3600):
    import sqlite3
    from datetime import datetime
    conn = sqlite3.connect("telemetry.db", timeout=10)
    cursor = conn.cursor()
    since = datetime.fromtimestamp(time.time() - 3600).strftime("%Y-%m-%d %H:%M:%S")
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


# Convenience functions for error logging
def log_error(agent, error_type, error_message, traceback="", context=None):
    TelemetryWriter().write_error(agent, error_type, error_message, traceback, context)


def log_execution_mistake(agent, category, description, correction):
    TelemetryWriter().write_execution_mistake(agent, category, description, correction)


def log_latency(agent, operation, latency_ms, p99_ms=None):
    TelemetryWriter().write_latency(agent, operation, latency_ms, p99_ms)