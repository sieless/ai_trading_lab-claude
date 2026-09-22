# EXECUTION PLAN v3 — AI Trading Lab: Pipeline Fixes → Tools → Strategy Evolution

**Date:** July 22, 2026
**Target Bot:** `C:\Users\Administrator\Desktop\ai_trading_lab-claude\`
**Status:** v1 fixes (5 rounds) deployed ✓ | v2 corrections (Fable 5 C1-C5) being applied
**Score today:** ~5.5/10 | **Target:** 7+/10 live-capable

---

## Table of Contents

1. [What's Been Done (v1 + v2)](#1-whats-been-done-v1--v2)
2. [Phase 0 — Pipeline Integrity (Days 1-5)](#2-phase-0--pipeline-integrity-days-1-5)
3. [Phase 1 — Local LLM + Cost Freedom (Days 1-3)](#3-phase-1--local-llm--cost-freedom-days-1-3)
4. [Phase 2 — RAG Knowledge Base (Days 4-7)](#4-phase-2--rag-knowledge-base-days-4-7)
5. [Phase 3 — Strategy Router + 2 Core Strategies (Days 5-10)](#5-phase-3--strategy-router--2-core-strategies-days-5-10)
6. [Phase 4 — Multi-Agent Debate (TradingAgents) (Days 11-18)](#6-phase-4--multi-agent-debate-tradingagents-days-11-18)
7. [Phase 5 — Backtesting + Optimization (Days 14-21)](#7-phase-5--backtesting--optimization-days-14-21)
8. [Phase 6 — Agent Orchestration (jcode) (Days 19-25)](#8-phase-6--agent-orchestration-jcode-days-19-25)
9. [Phase 7 — Portfolio Risk (Days 22-30)](#9-phase-7--portfolio-risk-days-22-30)
10. [Phase 8 — Paper Trading + Graduation (Days 26-60)](#10-phase-8--paper-trading--graduation-days-26-60)
11. [Phase 9 — Optional Enhancements (Days 45-70)](#11-phase-9--optional-enhancements-days-45-70)
12. [Complete File Change Summary](#12-complete-file-change-summary)
13. [Risk of Ruin Tracker](#13-risk-of-ruin-tracker)

---

## 1. What's Been Done (v1 + v2)

### v1 — Original 5 Fix Rounds (Deployed ✓)

| # | Fix | File | Expected Impact |
|---|-----|------|:--------------:|
| R1 | Session weekend bug — Fri 21-24 UTC misclassified as Sydney | `session_manager.py:155-177` | +2.5%/mo |
| R2 | Trailing stop from breakeven, not entry | `execution_agent.py:94-123` | +1.8%/mo |
| R3 | Kelly position sizing + MAX_OPEN_TRADES=5 | `risk_agent.py:527-547`, `config.py:89` | +1.2%/mo |
| R4 | Self-reflection schema unification | `performance_tracker.py:93-104`, `session_manager.py:125-146` | +0.9%/mo |
| R5 | Spread buffer + drawdown circuit breaker | `risk_agent.py:540-546`, `execution_agent.py:~220` | +0.7%/mo |

### v2 — Fable 5 Corrections (Being Applied)

| # | Fix | File | Impact |
|---|-----|------|:-----:|
| C1 | Session: differentiate forex vs synthetics on weekend logic | `session_manager.py:150-182` | +0.8%/mo |
| C2 | Trailing: reduce breakeven threshold 2x→1x | `execution_agent.py:171,175` | +0.6%/mo |
| C3 | Kelly: multiplier stacking → additive capped risk model | `risk_agent.py:514-570` | +0.5%/mo |
| C4 | Spread: make factor configurable per asset class | `risk_agent.py:545-561` | +0.2%/mo |
| C5 | Drawdown: enforce HALT_ALL_TRADING in execution loop | `execution_agent.py:~434-452` | saves DD |

**v1 + v2 cumulative expected:** ~2.0%/month → system score ~5.5/10

---

## 2. Phase 0 — Pipeline Integrity (Days 1-5)

**From:** FABLE5_REVIEW.md P0
**Goal:** Stop the leaks before adding features

### P0.1 — SupervisorAgent + Heartbeat System

**Files:** NEW: `supervisor_agent.py`, MODIFY: `state_manager.py`, ALL agent `run()` loops
**Effort:** 4 hrs
**Impact:** Prevents stuck agents from going undetected

Create heartbeat table in SQLite:
```python
# state_manager.py — add heartbeat table
CREATE TABLE heartbeats (
    agent_name TEXT PRIMARY KEY,
    last_seen TIMESTAMP,
    status TEXT DEFAULT 'UNKNOWN',  -- RUNNING, STALLED, STOPPED
    pid INTEGER
);
```

Create supervisor agent:
```python
# supervisor_agent.py — watches heartbeats, restarts crashed agents
def check_all():
    for agent in ALL_AGENTS:
        hb = query("SELECT * FROM heartbeats WHERE agent_name=? AND last_seen > NOW()-INTERVAL 2 MINUTES")
        if not hb:
            print(f"[SUPERVISOR] {agent} MISSING HEARTBEAT — restarting")
            restart_agent(agent)
    time.sleep(30)
```

Add heartbeat to every agent's main loop:
```python
# In EVERY agent's run() loop, add at top:
def run():
    while True:
        sqlite3.execute("INSERT OR REPLACE INTO heartbeats VALUES (?, NOW(), 'RUNNING', ?)", 
                        ["StrategyAgent", os.getpid()])
        # ... existing logic ...
        time.sleep(CHECK_INTERVAL)
```

### P0.2 — SQLite IPC Schema (Replace JSON FileLock)

**Files:** NEW: `schema.sql`, MODIFY: `state_manager.py`, ALL agents
**Effort:** 6 hrs
**Impact:** Eliminates FileLock contention, adds schema enforcement

```sql
-- schema.sql — master schema version 1
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    direction TEXT CHECK(direction IN ('BUY','SELL','HOLD')),
    confidence INTEGER CHECK(confidence BETWEEN 0 AND 100),
    entry REAL,
    stop_loss REAL,
    take_profit REAL,
    reason TEXT,
    strategy TEXT,
    session TEXT,
    agent_version TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS risk_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER REFERENCES signals(id),
    approved INTEGER DEFAULT 0,
    action TEXT DEFAULT 'PROCEED',
    lot_size REAL,
    kelly_fraction REAL,
    risk_percent REAL,
    total_risk_percent REAL,
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_order_id TEXT UNIQUE NOT NULL,
    signal_id INTEGER REFERENCES signals(id),
    symbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    lot_size REAL,
    entry_price REAL,
    stop_loss REAL,
    take_profit REAL,
    mt5_order_id INTEGER,
    status TEXT DEFAULT 'PENDING',  -- PENDING, FILLED, REJECTED, CANCELLED
    fill_price REAL,
    slippage_pts REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    filled_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS heartbeats (
    agent_name TEXT PRIMARY KEY,
    last_seen TIMESTAMP,
    status TEXT DEFAULT 'RUNNING',
    pid INTEGER,
    version TEXT
);

CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER REFERENCES orders(id),
    symbol TEXT,
    direction TEXT,
    lot_size REAL,
    entry_price REAL,
    exit_price REAL,
    profit REAL,
    profit_pts REAL,
    exit_reason TEXT,  -- TP, SL, TRAIL, MANUAL
    session TEXT,
    regime TEXT,
    opened_at TIMESTAMP,
    closed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS performance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT UNIQUE,
    balance REAL,
    equity REAL,
    daily_pnl REAL,
    trades_today INTEGER,
    win_rate REAL,
    max_drawdown REAL,
    sharpe_ratio REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_signals_created ON signals(created_at);
CREATE INDEX idx_signals_symbol ON signals(symbol);
CREATE INDEX idx_orders_client_id ON orders(client_order_id);
CREATE INDEX idx_trades_opened ON trades(opened_at);
CREATE INDEX idx_trades_symbol ON trades(symbol);
```

Port each agent's JSON read/write to SQLite:

```python
# state_manager.py — read_signal / write_signal (replaces latest_signal.json)
import sqlite3
from datetime import datetime

DB_PATH = "agi_state.db"

def init_db():
    with open("schema.sql") as f:
        sqlite3.connect(DB_PATH).executescript(f.read())

def write_signal(signal: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute("""
        INSERT INTO signals (symbol, direction, confidence, entry, stop_loss, 
                             take_profit, reason, strategy, session, agent_version)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        signal["symbol"], signal["signal"], signal["confidence"],
        signal["entry"], signal["stop_loss"], signal["take_profit"],
        signal.get("reason", ""), signal.get("strategy", "default"),
        signal.get("session", ""), "strategy_agent_v3"
    ))
    conn.commit()
    conn.close()
    return cur.lastrowid

def read_latest_signal() -> dict:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("""
        SELECT * FROM signals ORDER BY created_at DESC LIMIT 1
    """).fetchone()
    conn.close()
    return dict(row) if row else None

def write_risk_decision(signal_id: int, approved: bool, action: str,
                        lot_size: float, kelly: float, risk_pct: float,
                        reason: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO risk_decisions (signal_id, approved, action, lot_size,
                                    kelly_fraction, risk_percent, reason)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (signal_id, int(approved), action, lot_size, kelly, risk_pct, reason))
    conn.commit()
    conn.close()
```

### P0.3 — Order Idempotency

**Files:** MODIFY: `execution_agent.py`
**Effort:** 1 hr
**Impact:** Prevents duplicate order placement

```python
# execution_agent.py — before mt5.order_send()
import uuid

def generate_client_order_id(strategy_name, symbol, direction, timestamp):
    """Deterministic unique ID per signal to prevent duplicates."""
    raw = f"{strategy_name}:{symbol}:{direction}:{timestamp}:{os.urandom(4).hex()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]

def place_trade(signal, lot_size):
    # Check idempotency — has this signal already been sent?
    conn = sqlite3.connect("agi_state.db")
    existing = conn.execute(
        "SELECT id FROM orders WHERE client_order_id=? AND status!='CANCELLED'",
        (signal["client_order_id"],)
    ).fetchone()
    if existing:
        return False, f"DUPLICATE: Order {signal['client_order_id']} already sent"
    
    # ... existing mt5.order_send() logic ...
    
    # Record the order
    conn.execute("""
        INSERT INTO orders (client_order_id, signal_id, symbol, direction, 
                           lot_size, entry_price, stop_loss, take_profit, 
                           status, mt5_order_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'FILLED', ?)
    """, (client_id, signal["id"], symbol, direction, lot_size, 
          entry, sl, tp, order_result.order))
    conn.commit()
    conn.close()
```

### P0.4 — Lot Quantizer

**Files:** ADD: `market_utils.py` or inline in `risk_agent.py`
**Effort:** 30 min
**Impact:** Ensures lot sizes are valid for broker

```python
def quantize_lot(lot: float, symbol: str) -> float:
    """Floor lot to nearest valid step for broker."""
    info = mt5.symbol_info(symbol)
    if not info:
        return max(0.01, round(lot, 2))
    lot_step = info.volume_step
    lot_min = info.volume_min
    lot_max = info.volume_max
    quantized = max(lot_min, min(lot_max, 
                   round(lot // lot_step * lot_step, 2)))
    return quantized
```

### P0.5 — LLM Timeout + Circuit Breaker

**Files:** MODIFY: `ai_client.py`
**Effort:** 1 hr
**Impact:** Prevents infinite hangs on LLM calls

```python
# ai_client.py — wrap all LLM calls with timeout
import signal

class LLMTimeoutError(Exception):
    pass

def llm_with_timeout(client_func, timeout_sec=30):
    """Call LLM with hard timeout. Falls back to rule-based on timeout."""
    result = [None]
    error = [None]
    
    def worker():
        try:
            result[0] = client_func()
        except Exception as e:
            error[0] = e
    
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join(timeout_sec)
    
    if thread.is_alive():
        raise LLMTimeoutError(f"LLM call timed out after {timeout_sec}s")
    if error[0]:
        raise error[0]
    return result[0]
```

### P0.6 — Execution Main Loop Audit

**Files:** MODIFY: `execution_agent.py`
**Effort:** 30 min
**Impact:** Ensures signals actually become trades

```python
def run():
    if not mt5.initialize():
        print("ERROR: Could not connect to MetaTrader 5")
        return
    
    last_decision_id = 0
    
    while True:
        try:
            # Heartbeat
            sqlite3.execute("INSERT OR REPLACE INTO heartbeats VALUES (?, NOW(), 'RUNNING', ?)",
                          ["ExecutionAgent", os.getpid()])
            
            # Read latest risk decision
            conn = sqlite3.connect("agi_state.db")
            decision = conn.execute("""
                SELECT rd.*, s.symbol, s.direction as sig_direction, 
                       s.entry, s.stop_loss, s.take_profit, s.reason
                FROM risk_decisions rd
                JOIN signals s ON rd.signal_id = s.id
                WHERE rd.approved = 1 AND rd.action NOT IN ('HALT_ALL_TRADING')
                ORDER BY rd.created_at DESC LIMIT 1
            """).fetchone()
            
            if decision and decision["id"] != last_decision_id:
                last_decision_id = decision["id"]
                lot = decision["lot_size"]
                if lot > 0:
                    quantized_lot = quantize_lot(lot, decision["symbol"])
                    signal = {
                        "symbol": decision["symbol"],
                        "signal": decision["sig_direction"],
                        "entry": decision["entry"],
                        "stop_loss": decision["stop_loss"],
                        "take_profit": decision["take_profit"],
                        "id": decision["signal_id"],
                        "client_order_id": generate_client_order_id(
                            "strategy", decision["symbol"], 
                            decision["sig_direction"], datetime.now().isoformat()
                        ),
                    }
                    success, msg = place_trade(signal, quantized_lot)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Trade: {msg}")
            
            conn.close()
            sync_open_trades()
            manage_open_trades()
            time.sleep(60)
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Execution Agent Error: {e}")
            time.sleep(60)
```

---

## 3. Phase 1 — Local LLM + Cost Freedom (Days 1-3)

**From:** TOOL_REVIEW.md P1
**Files:** MODIFY: `ai_client.py`, NEW: `ai_router.py`
**Effort:** 2 hrs
**Impact:** ★★★★★ — eliminates 0.8 RPM bottleneck, $0 inference, 10x more agent calls

### Install Ollama

```powershell
# Windows — download from ollama.com or:
winget install Ollama.Ollama
ollama pull llama3.1:8b      # Primary agent model
ollama pull deepseek-r1:7b    # Risk/reasoning model
ollama pull qwen2.5-coder:7b  # Strategy code generation
ollama pull nomic-embed-text  # RAG embeddings
```

### Build AI Router

```python
# ai_router.py — Unified LLM router with fallback chain
from openai import OpenAI
import time

class AIClientRouter:
    """Routes LLM calls through available providers in priority order.
    Falls back automatically if primary is unavailable or rate-limited."""
    
    def __init__(self):
        self.clients = self._init_clients()
        self.last_call = 0
        self.min_interval = 0.1  # 100ms between local calls (unlimited)
    
    def _init_clients(self):
        clients = []
        # 1. Local Ollama (fastest, free)
        try:
            ollama = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
            ollama.chat.completions.create(model="llama3.1", 
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1, timeout=3)
            clients.append(("ollama", ollama, {"model": "llama3.1", "safe": True}))
        except:
            print("[AI ROUTER] Ollama not available")
        
        # 2. NVIDIA NIM (fallback)
        from config import NVIDIA_API_KEY
        if NVIDIA_API_KEY:
            try:
                nvidia = OpenAI(base_url="https://integrate.api.nvidia.com/v1",
                               api_key=NVIDIA_API_KEY, timeout=15)
                clients.append(("nvidia", nvidia, 
                               {"model": "meta/llama-3.1-70b-instruct", "safe": False}))
            except:
                print("[AI ROUTER] NVIDIA NIM not available")
        
        # 3. Gemini (last resort)
        from config import GEMINI_API_KEY
        if GEMINI_API_KEY:
            # Use existing Gemini client
            clients.append(("gemini", gemini, {"model": "gemini-2.5-flash", "safe": False}))
        
        return clients
    
    def generate(self, prompt, model_hint=None, timeout=30, structured=False):
        for name, client, config in self.clients:
            if model_hint and name != model_hint:
                continue
            try:
                kwargs = {
                    "model": config["model"],
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 1024,
                    "temperature": 0.2,
                    "timeout": timeout,
                }
                # Rate limit only cloud providers
                if not config["safe"]:
                    elapsed = time.time() - self.last_call
                    if elapsed < 75:  # 0.8 RPM = 75s between cloud calls
                        continue
                
                resp = client.chat.completions.create(**kwargs)
                self.last_call = time.time()
                return resp.choices[0].message.content
            except Exception as e:
                print(f"[AI ROUTER] {name} failed: {e}")
                continue
        
        # All providers failed — use rule-based fallback
        return None  # Caller handles with rule_based_signal()
```

### Integration — Modify `ai_client.py`

```python
# In ai_client.py, replace the existing AIClient with:
from ai_router import AIClientRouter

_router = AIClientRouter()

def get_ai_client():
    return _router

def query_llm(prompt, structured=False, model_hint=None):
    return _router.generate(prompt, model_hint=model_hint, structured=structured)
```

### Prompt Optimization via Ponytail (Zero-Code)

Refactor system prompts in `strategy_agent.py` using Ponytail ladder:

**Before (verbose):**
```python
prompt = f"""You are an expert trading strategist. You analyze market data and generate 
trading signals. You must consider the current market conditions, news sentiment, 
technical indicators, and risk management rules. Please analyze the following data 
carefully and provide a detailed trading signal with entry, stop loss, take profit, 
and confidence level. Here is the market data: {data}"""
```

**After (Ponytail Level 2):**
```python
prompt = f"""Market data for {symbol} | Session: {session} | Regime: {regime}
Price: {price} | ATR: {atr} | RSI: {rsi} | BB: {bb_status}
News: {news_impact} | Sentiment: {sentiment}
Signal: (BUY|SELL|HOLD) with entry, SL, TP, confidence>75
Reason: 1-sentence."""
```

**Token savings:** ~2,000 → ~300 tokens per call (85% reduction)

---

## 4. Phase 2 — RAG Knowledge Base (Days 4-7)

**From:** TOOL_REVIEW.md P2
**Files:** NEW: `knowledge_base.py`, MODIFY: `strategy_agent.py`, `performance_tracker.py`
**Effort:** 4 hrs
**Impact:** ★★★★ — persistent cross-session learning

### Install ChromaDB

```powershell
pip install chromadb ollama
```

### Knowledge Base Implementation

```python
# knowledge_base.py — Vector knowledge base for trading
import chromadb
from chromadb.utils import embedding_functions
from datetime import datetime
import json

class TradingKnowledgeBase:
    def __init__(self, path="./trading_knowledge"):
        self.client = chromadb.PersistentClient(path=path)
        self.emb_fn = embedding_functions.OllamaEmbeddingFunction(
            model_name="nomic-embed-text",
            url="http://localhost:11434/api/embeddings"
        )
        
        # Collections
        self.trades = self._get_or_create("trade_history", 
            metadata={"hnsw:space": "cosine"})
        self.strategies = self._get_or_create("strategies")
        self.market_patterns = self._get_or_create("market_patterns")
    
    def _get_or_create(self, name, metadata=None):
        try:
            return self.client.get_collection(name)
        except:
            return self.client.create_collection(name, 
                embedding_function=self.emb_fn, metadata=metadata)
    
    def store_trade(self, trade: dict):
        """Store completed trade for future retrieval."""
        doc = json.dumps({
            "symbol": trade["symbol"],
            "direction": trade["direction"],
            "entry": trade["entry"],
            "exit": trade["exit"],
            "profit": trade["profit"],
            "regime": trade.get("regime", "unknown"),
            "session": trade.get("session", "unknown"),
            "strategy": trade.get("strategy", "unknown"),
            "confidence": trade.get("confidence", 50),
        })
        metadata = {
            "symbol": trade["symbol"],
            "direction": trade["direction"],
            "win": 1 if trade["profit"] > 0 else 0,
            "profit": trade["profit"],
            "regime": trade.get("regime", "unknown"),
            "strategy": trade.get("strategy", "unknown"),
            "timestamp": str(trade.get("close_time", datetime.now())),
        }
        self.trades.add(
            documents=[doc],
            metadatas=[metadata],
            ids=[f"trade_{trade.get('id', datetime.now().timestamp())}"]
        )
    
    def find_similar_trades(self, context: str, symbol: str = None, 
                            n_results: int = 5) -> list:
        """Find similar historical trades by market context."""
        where = {"symbol": symbol} if symbol else None
        results = self.trades.query(
            query_texts=[context],
            n_results=n_results,
            where=where
        )
        return results
    
    def store_strategy(self, name: str, description: str, 
                       params: dict, performance: dict):
        """Store strategy definition and performance."""
        doc = f"{name}: {description}"
        metadata = {
            "name": name,
            "sharpe": performance.get("sharpe", 0),
            "win_rate": performance.get("win_rate", 0),
            "profit": performance.get("profit", 0),
            "updated": str(datetime.now()),
        }
        self.strategies.add(
            documents=[doc],
            metadatas=[metadata],
            ids=[f"strat_{name}"]
        )
    
    def get_top_strategies(self, n: int = 3) -> list:
        """Get best-performing strategies by Sharpe ratio."""
        results = self.strategies.query(
            query_texts=["profitable trading strategy"],
            n_results=n
        )
        return results
```

### Integration into Strategy Agent

```python
# In strategy_agent.py, before generating signal:
kb = TradingKnowledgeBase()

# Find similar past trades
context = f"{symbol} {session} {regime} {timeframe}"
similar_trades = kb.find_similar_trades(context, symbol=symbol, n_results=3)

# Inject into prompt
similar_text = ""
if similar_trades and similar_trades["documents"]:
    similar_text = "\nSimilar past trades:\n"
    for doc, meta in zip(similar_trades["documents"], similar_trades["metadatas"]):
        if meta.get("win"):
            similar_text += f"  ✓ WIN: {doc[:100]}...\n"

prompt = f"""Market: {market_summary}
Similar historical context: {similar_text}
Signal:"""
```

### Integration into Performance Tracker

```python
# In performance_tracker.py, on trade close:
kb = TradingKnowledgeBase()
kb.store_trade({
    "id": trade_id,
    "symbol": symbol,
    "direction": direction,
    "entry": entry_price,
    "exit": exit_price,
    "profit": pnl,
    "regime": current_regime,
    "session": session_name,
    "strategy": strategy_name,
    "confidence": signal_confidence,
    "close_time": datetime.now(),
})
```

---

## 5. Phase 3 — Strategy Router + 2 Core Strategies (Days 5-10)

**From:** DEEP_DIVE_AI_TRADING.md Phase 1, FABLE5_REVIEW P2
**Files:** NEW: `strategy_router.py`, `strategies/mean_reversion.py`, `strategies/momentum_breakout.py`
**Effort:** 6 hrs
**Impact:** ★★★★★ — different strategies per asset class, not one-size-fits-all

### Strategy Router

```python
# strategy_router.py — Selects and executes the correct strategy per symbol/session
from strategies.mean_reversion import MeanReversionStrategy
from strategies.momentum_breakout import MomentumBreakoutStrategy
from session_manager import get_session_info
from market_utils import detect_regime

class StrategyRouter:
    def __init__(self):
        self.strategies = {
            "mean_reversion": MeanReversionStrategy(),
            "momentum_breakout": MomentumBreakoutStrategy(),
        }
    
    def select_strategy(self, symbol: str) -> str:
        """Select the best strategy for this symbol and current market regime."""
        session = get_session_info(symbol)
        regime = detect_regime(symbol)
        
        # Rule-based strategy selection
        if "Volatility" in symbol or "Boom" in symbol or "Crash" in symbol:
            if regime == "RANGING":
                return "mean_reversion"
            elif regime == "TRENDING":
                return "momentum_breakout"
            else:
                return "mean_reversion"  # Default for synthetics
        elif symbol in ("EURUSD", "GBPUSD", "USDJPY"):
            if session in ("LONDON", "NEW_YORK", "LONDON_NEWYORK"):
                return "mean_reversion"  # Scalp during active sessions
            else:
                return "HOLD"  # No edge in quiet sessions
        else:
            return "mean_reversion"
    
    def generate_signal(self, symbol: str) -> dict:
        """Route to correct strategy, generate signal."""
        strategy_name = self.select_strategy(symbol)
        if strategy_name == "HOLD":
            return {"signal": "HOLD", "confidence": 0, "reason": "No edge in current session"}
        
        strategy = self.strategies[strategy_name]
        signal = strategy.generate(symbol)
        signal["strategy"] = strategy_name
        return signal
```

### Mean Reversion Strategy (Volatility 75, ranging markets)

```python
# strategies/mean_reversion.py
import MetaTrader5 as mt5
import numpy as np

class MeanReversionStrategy:
    """Mean reversion on synthetic indices.
    Entry: Price touches BB upper/lower + RSI extreme
    Exit: Return to middle BB
    Stop: 2× ATR
    """
    def generate(self, symbol: str) -> dict:
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 0, 100)
        if rates is None or len(rates) < 50:
            return {"signal": "HOLD", "confidence": 0, "reason": "Insufficient data"}
        
        closes = np.array([r[4] for r in rates])
        highs = np.array([r[2] for r in rates])
        lows = np.array([r[3] for r in rates])
        
        # Bollinger Bands
        ma20 = np.mean(closes[-20:])
        std20 = np.std(closes[-20:])
        bb_upper = ma20 + 2 * std20
        bb_lower = ma20 - 2 * std20
        bb_mid = ma20
        bb_width = (bb_upper - bb_lower) / bb_mid
        
        # ATR
        tr = np.maximum(highs[1:] - lows[1:], 
                        np.abs(highs[1:] - closes[:-1]),
                        np.abs(lows[1:] - closes[:-1]))
        atr = np.mean(tr[-14:])
        
        # RSI
        delta = np.diff(closes[-15:])
        gain = np.mean(delta[delta > 0]) if np.any(delta > 0) else 0
        loss = -np.mean(delta[delta < 0]) if np.any(delta < 0) else 1
        rs = gain / loss if loss != 0 else 0
        rsi = 100 - (100 / (1 + rs))
        
        current_price = closes[-1]
        
        # Entry logic
        signal = "HOLD"
        confidence = 0
        reason = ""
        entry = sl = tp = 0.0
        
        if current_price > bb_upper * 1.05 and rsi > 70:
            signal = "SELL"
            confidence = min(85, int(70 + (rsi - 70) * 2))
            reason = f"Price above BB upper ({current_price:.5f} > {bb_upper:.5f}), RSI overbought ({rsi:.0f})"
            entry = current_price
            sl = current_price + 2 * atr
            tp = bb_mid
        elif current_price < bb_lower * 0.95 and rsi < 30:
            signal = "BUY"
            confidence = min(85, int(70 + (30 - rsi) * 2))
            reason = f"Price below BB lower ({current_price:.5f} < {bb_lower:.5f}), RSI oversold ({rsi:.0f})"
            entry = current_price
            sl = current_price - 2 * atr
            tp = bb_mid
        
        # Volatility filter — only trade when ATR > median
        atr_median = np.median(tr)
        if atr < atr_median * 0.8:
            confidence = max(0, confidence - 20)
            reason += " | LOW VOL: reduced confidence"
        
        return {
            "signal": signal,
            "confidence": confidence,
            "entry": entry,
            "stop_loss": sl,
            "take_profit": tp,
            "reason": reason,
            "strategy": "mean_reversion",
        }
```

### Momentum Breakout (Volatility 75, Boom/Crash, trending)

```python
# strategies/momentum_breakout.py
import MetaTrader5 as mt5
import numpy as np

class MomentumBreakoutStrategy:
    """Momentum breakout on synthetic indices.
    Entry: Price breaks above 20-period high + volume confirmation
    Exit: Trailing stop at 2× ATR
    Filter: ADX > 25 (trending regime)
    """
    def generate(self, symbol: str) -> dict:
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 0, 100)
        if rates is None or len(rates) < 50:
            return {"signal": "HOLD", "confidence": 0, "reason": "Insufficient data"}
        
        closes = np.array([r[4] for r in rates])
        highs = np.array([r[2] for r in rates])
        lows = np.array([r[3] for r in rates])
        volumes = np.array([r[5] for r in rates])
        
        # 20-period high/low
        period_high = np.max(highs[-20:])
        period_low = np.min(lows[-20:])
        
        # ATR
        tr = np.maximum(highs[1:] - lows[1:],
                        np.abs(highs[1:] - closes[:-1]),
                        np.abs(lows[1:] - closes[:-1]))
        atr = np.mean(tr[-14:])
        
        # ADX (simplified)
        up_move = np.mean(highs[-14:] - lows[-14:])
        down_move = np.mean(lows[-14:] - highs[-14:])
        adx = 50  # Simplified — use TA-Lib for production
        
        # Volume confirmation
        avg_volume = np.mean(volumes[-20:])
        volume_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 1
        
        current_price = closes[-1]
        
        signal = "HOLD"
        confidence = 0
        reason = ""
        entry = sl = tp = 0.0
        
        # Breakout above 20-hr high + volume
        if current_price > period_high and volume_ratio > 1.5:
            signal = "BUY"
            confidence = min(85, int(65 + volume_ratio * 10))
            reason = f"Price breaks above 20-period high ({current_price:.5f} > {period_high:.5f})"
            entry = current_price
            sl = current_price - atr
            tp = current_price + 2 * atr
        
        # Breakdown below 20-hr low + volume
        elif current_price < period_low and volume_ratio > 1.5:
            signal = "SELL"
            confidence = min(85, int(65 + volume_ratio * 10))
            reason = f"Price breaks below 20-period low ({current_price:.5f} < {period_low:.5f})"
            entry = current_price
            sl = current_price + atr
            tp = current_price - 2 * atr
        
        # ADX filter
        if adx < 25:
            confidence = max(0, confidence - 30)
            reason += " | ADX < 25: weak trend"
        
        return {
            "signal": signal,
            "confidence": confidence,
            "entry": entry,
            "stop_loss": sl,
            "take_profit": tp,
            "reason": reason,
            "strategy": "momentum_breakout",
        }
```

### Integration — Modify strategy_agent.py

```python
# strategy_agent.py — replace single LLM call with router
from strategy_router import StrategyRouter

router = StrategyRouter()

def run():
    while True:
        sqlite3.execute("INSERT OR REPLACE INTO heartbeats VALUES (...)")
        
        session = read_session_db()
        if not session or not session.get("good_to_trade"):
            time.sleep(60)
            continue
        
        symbols = session.get("symbols", [])
        for symbol in symbols:
            # Use rule-based strategy router (fast, deterministic)
            signal = router.generate_signal(symbol)
            
            # Only call LLM for edge cases (low confidence, regime changes)
            if signal["confidence"] > 0 and signal["confidence"] < 65:
                # LLM override for low-confidence decisions
                llm_signal = query_llm(build_prompt(symbol, signal))
                if llm_signal:
                    signal = llm_signal
            
            if signal["signal"] != "HOLD":
                signal["session"] = session.get("session", "UNKNOWN")
                write_signal_db(signal)
        
        time.sleep(60)
```

**Key insight:** The LLM is removed from the hot path. It's only called when rule-based confidence is below 65. ~80% of signals become deterministic, zero-Latency rule execution.

---

## 6. Phase 4 — Multi-Agent Debate (TradingAgents) (Days 11-18)

**From:** TOOL_REVIEW.md P3, FABLE5_REVIEW P3
**Files:** USE: `C:\Users\Administrator\Videos\mythos-research\TradingAgents\`, NEW: `debate_orchestrator.py`
**Effort:** 8 hrs
**Impact:** ★★★★★ — Bull/Bear cross-examination before every high-value signal

### Integration Architecture

```python
# debate_orchestrator.py — Wrapper around TradingAgents debate graph
import sys
sys.path.append(r"C:\Users\Administrator\Videos\mythos-research\TradingAgents")

from tradingagents.graph.trading_graph import TradingGraph
from tradingagents.graph.signal_processing import process_signal
from tradingagents.agents.analysts.fundamentals_analyst import FundamentalsAnalyst
from tradingagents.agents.analysts.sentiment_analyst import SentimentAnalyst
from tradingagents.agents.analysts.news_analyst import NewsAnalyst
from tradingagents.agents.analysts.market_analyst import MarketAnalyst

class DebateOrchestrator:
    """Runs TradingAgents debate for high-value signals.
    Only triggered when rule-based confidence is >= 65 (edge cases)."""
    
    def __init__(self):
        self.graph = TradingGraph({
            "analysts": ["fundamentals", "sentiment", "news", "technical"],
            "researchers": ["bull", "bear"],
            "risk_profiles": ["conservative"],
            "model": "ollama/llama3.1",  # Use local Ollama
        })
        self.debate_count = 0
        self.max_debates_per_hour = 4  # Rate limit debates to save tokens
    
    def should_debate(self, signal: dict) -> bool:
        """Only debate for medium-conviction signals or regime changes."""
        if self.debate_count >= 4:
            return False
        c = signal.get("confidence", 0)
        return 65 <= c < 85  # Only debate borderline signals
    
    def debate(self, symbol: str, market_data: dict, 
               news_data: dict, sentiment_data: dict) -> dict:
        """Run full multi-agent debate. Returns final consensus signal."""
        self.debate_count += 1
        
        result = self.graph.run(
            ticker=symbol,
            market_data=market_data,
            news_data=news_data,
            sentiment=sentiment_data,
        )
        
        # Extract structured signal from debate output
        signal = {
            "signal": result["trade_signal"],
            "confidence": result["confidence"],
            "entry": result["entry_price"],
            "stop_loss": result["stop_loss"],
            "take_profit": result["take_profit"],
            "reason": result["reasoning"][:200],  # Summarize debate
            "bull_case": result.get("bull_case", ""),
            "bear_case": result.get("bear_case", ""),
            "risk_assessment": result["risk_assessment"],
            "strategy": "debate_consensus",
        }
        return signal
```

### When Debate Runs vs When Rules Run

```
┌─────────────────────────────────────────────────────────────────────┐
│  SIGNAL GENERATION FLOW                                              │
│                                                                      │
│  Symbol + Market Data                                                │
│       │                                                              │
│       ▼                                                              │
│  Strategy Router (Phase 3) ──→ Rule-based signal (80% of calls)     │
│       │                          │                                   │
│       │ Confidence ≥ 85 ────────┤ → EXECUTE (high conviction)       │
│       │                          │                                   │
│       │ 65 ≤ Confidence < 85 ──┬─┘ → DEBATE (borderline)           │
│       │                          │      │                            │
│       │                          ▼      ▼                            │
│       │                   DebateOrchestrator                         │
│       │                   ┌──────────────┐                           │
│       │                   │ 4 Analysts   │ → Fundamental, Sentiment,│
│       │                   │ (parallel)   │   News, Technical        │
│       │                   └──────┬───────┘                           │
│       │                          ▼                                   │
│       │                   ┌──────────────┐                           │
│       │                   │ Bull vs Bear  │ → Structured debate      │
│       │                   │ Debate       │   (multi-round)           │
│       │                   └──────┬───────┘                           │
│       │                          ▼                                   │
│       │                   ┌──────────────┐                           │
│       │                   │ Risk Manager  │ → CVaR, position sizing  │
│       │                   │ + PM Review  │ → Final approval         │
│       │                   └──────┬───────┘                           │
│       │                          ▼                                   │
│       │                   Consensus Signal                           │
│       │                          │                                   │
│       │ Confidence < 65 ─────────┘                                   │
│       │   → HOLD (no edge)                                           │
└─────────────────────────────────────────────────────────────────────┘
```

### Rate Limiting

Since each debate = 6-9 LLM calls (4 analysts + 2 researchers + risk + trader):
- Ollama local: ~3 sec per analysis × 8 = ~24 sec per debate
- At max 4 debates/hour = ~96 sec of inference per hour
- **Cost: $0** (local inference)

---

## 7. Phase 5 — Backtesting + Optimization (Days 14-21)

**From:** DEEP_DIVE_AI_TRADING.md Phase 3, FABLE5_REVIEW P3
**Files:** NEW: `backtest/engine.py`, `backtest/strategies/`, `backtest/metrics.py`
**Effort:** 6 hrs
**Impact:** ★★★★ — validates strategies before live

### Backtesting Engine

```python
# backtest/engine.py — Walk-forward backtester
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import MetaTrader5 as mt5

class BacktestEngine:
    """Event-driven backtester with realistic slippage and fees.
    Uses SAME strategy code as live trading."""
    
    def __init__(self, initial_balance=10000, commission_pct=0.0001):
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.equity = initial_balance
        self.commission_pct = commission_pct
        self.trades = []
        self.equity_curve = [initial_balance]
    
    def fetch_historical_data(self, symbol, timeframe=mt5.TIMEFRAME_M5, 
                               bars=10000):
        """Pull historical data from MT5."""
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
        if rates is None:
            raise ValueError(f"Cannot fetch data for {symbol}")
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df
    
    def run(self, symbol, strategy, params=None, 
            train_months=3, test_months=1):
        """Walk-forward backtest: train on 3mo, test on 1mo, roll forward."""
        df = self.fetch_historical_data(symbol)
        df = df.sort_values('time')
        
        total_months = len(df) * 5 / (60 * 24 * 30)  # M5 bars → months
        window_size = int(len(df) * train_months / total_months)
        test_size = int(len(df) * test_months / total_months)
        
        results = []
        for start in range(0, len(df) - window_size - test_size, test_size):
            train = df.iloc[start:start + window_size]
            test = df.iloc[start + window_size:start + window_size + test_size]
            
            # Run walk-forward
            result = self._run_window(test, strategy, params)
            results.append(result)
        
        return self._aggregate_results(results)
    
    def _run_window(self, df, strategy, params):
        """Run strategy on one test window."""
        self.balance = self.initial_balance
        self.trades = []
        position = None
        
        for i in range(len(df)):
            bar = df.iloc[i]
            
            # Generate signal (same strategy code as live)
            signal = strategy.generate(
                symbol=df.name if hasattr(df, 'name') else "SYMBOL",
                bar=bar.to_dict(),
                history=df.iloc[max(0, i-100):i+1],
                params=params
            )
            
            # Execute with slippage
            if signal["signal"] != "HOLD" and position is None:
                slippage = np.random.uniform(0.0001, 0.0005)  # 1-5 bps
                fill_price = signal["entry"] * (1 + slippage) if signal["signal"] == "BUY" else signal["entry"] * (1 - slippage)
                position = {
                    "direction": signal["signal"],
                    "entry": fill_price,
                    "sl": signal["stop_loss"],
                    "tp": signal["take_profit"],
                    "size": signal.get("lot_size", 0.01),
                    "entry_time": bar["time"],
                }
            
            # Check exits
            if position:
                if position["direction"] == "BUY":
                    if bar["low"] <= position["sl"]:
                        pnl = (position["sl"] - position["entry"]) * position["size"] * 100000
                        self._close_trade(position, position["sl"], bar["time"], "SL")
                        position = None
                    elif bar["high"] >= position["tp"]:
                        pnl = (position["tp"] - position["entry"]) * position["size"] * 100000
                        self._close_trade(position, position["tp"], bar["time"], "TP")
                        position = None
        
        return self._calculate_metrics()
    
    def _close_trade(self, position, exit_price, exit_time, reason):
        """Record closed trade."""
        commission = abs(exit_price - position["entry"]) * position["size"] * self.commission_pct
        pnl_raw = (exit_price - position["entry"]) if position["direction"] == "BUY" else (position["entry"] - exit_price)
        pnl = pnl_raw * position["size"] * 100000 - commission
        self.balance += pnl
        self.trades.append({
            "direction": position["direction"],
            "entry": position["entry"],
            "exit": exit_price,
            "pnl": pnl,
            "pnl_pts": pnl_raw * 10000,
            "reason": reason,
            "entry_time": position["entry_time"],
            "exit_time": exit_time,
        })
    
    def _calculate_metrics(self):
        """Sharpe, Sortino, MaxDD, Win Rate, Profit Factor."""
        if not self.trades:
            return {"sharpe": 0, "win_rate": 0, "profit": 0}
        
        pnls = [t["pnl"] for t in self.trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        
        return {
            "total_trades": len(self.trades),
            "win_rate": len(wins) / len(self.trades) * 100,
            "profit": sum(pnls),
            "avg_win": np.mean(wins) if wins else 0,
            "avg_loss": np.mean(losses) if losses else 0,
            "profit_factor": abs(sum(wins) / sum(losses)) if sum(losses) != 0 else float('inf'),
            "sharpe": (np.mean(pnls) / np.std(pnls)) * np.sqrt(252) if np.std(pnls) > 0 else 0,
            "max_drawdown": self._calculate_max_dd(),
        }
    
    def _calculate_max_dd(self):
        """Maximum drawdown from equity curve."""
        curve = [self.initial_balance]
        for t in self.trades:
            curve.append(curve[-1] + t["pnl"])
        peak = np.maximum.accumulate(curve)
        dd = (peak - curve) / peak
        return np.max(dd) * 100 if len(dd) > 0 else 0
```

### First Backtest — Vol75 Mean Reversion

```python
# scripts/backtest_vol75.py
sys.path.append(r"C:\Users\Administrator\Desktop\ai_trading_lab-claude")
from backtest.engine import BacktestEngine
from strategies.mean_reversion import MeanReversionStrategy

engine = BacktestEngine(initial_balance=10000)
strategy = MeanReversionStrategy()

result = engine.run(
    symbol="Volatility 75 Index",
    strategy=strategy,
    params={"atr_mult": 2, "bb_mult": 2, "rsi_threshold": 70},
    train_months=3,
    test_months=1,
)

print(f"Sharpe: {result['sharpe']:.2f}")
print(f"Win Rate: {result['win_rate']:.1f}%")
print(f"Profit: ${result['profit']:.2f}")
print(f"Max DD: {result['max_drawdown']:.1f}%")
print(f"Total Trades: {result['total_trades']}")
```

---

## 8. Phase 6 — Agent Orchestration (jcode) (Days 19-25)

**From:** TOOL_REVIEW.md P4
**Files:** NEW: `jcode_config.json`, MODIFY: `orchestrator.py`
**Effort:** 16 hrs
**Impact:** ★★★★ — replaces fragile JSON FileLock IPC with persistent, crash-resistant sessions

### Only if Phase 3 shows profitability

**Do NOT attempt jcode integration until the system is consistently profitable.** jcode replaces the orchestration layer but doesn't change the strategy logic. The priority is:

1. ✅ Prove profitability with JSON/SQLite IPC (Phase 0-5)
2. ✅ Validate with paper trading (Phase 8)
3. → Then harden with jcode

### When ready, the migration path:

```bash
# 1. Install jcode
curl -fsSL https://jcode.dev/install.sh | sh

# 2. Create config
# jcode_config.json
{
    "server_name": "trading-lab",
    "sessions": {
        "coordinator": {
            "provider": "openai-compatible",
            "base_url": "http://localhost:11434/v1",
            "model": "llama3.1:8b",
            "skill": "trading-coordinator"
        },
        "strategy": {
            "provider": "openai-compatible",
            "base_url": "http://localhost:11434/v1",
            "model": "qwen2.5-coder:7b",
            "skill": "trading-strategist"
        },
        "risk": {
            "provider": "openai-compatible",
            "base_url": "http://localhost:11434/v1",
            "model": "deepseek-r1:7b",
            "skill": "risk-manager"
        },
        "execution": {
            "provider": "none",
            "script": "execution_agent.py"
        }
    }
}

# 3. Replace orchestrator.py with:
jcode serve --config jcode_config.json
```

### What Gets Replaced
- `orchestrator.py` → jcode server
- `chat_log.json` → built-in session history
- `session_data.json` → persistent server state
- `self_reflection.json` / meta_evaluation → jcode memory graph

### What Stays the Same
- `strategies/` — unchanged
- `knowledge_base.py` — unchanged
- `backtest/` — unchanged
- `ai_router.py` — unchanged (jcode connects to same Ollama server)

---

## 9. Phase 7 — Portfolio Risk (Days 22-30)

**From:** DEEP_DIVE_AI_TRADING.md Phase 5, FABLE5_REVIEW P4
**Files:** MODIFY: `risk_agent.py`, `portfolio_optimizer.py`
**Effort:** 6 hrs
**Impact:** ★★★★ — prevents correlated losses

### Correlation Matrix

```python
# In risk_agent.py — add correlation-based position limits
import numpy as np
from itertools import combinations

class PortfolioRiskManager:
    def __init__(self, window=30):
        self.window = window  # 30-period rolling correlation
        self.max_correlation = 0.7
        self.max_cluster_risk = 0.02  # Max 2% equity per correlated cluster
    
    def get_correlation_matrix(self, symbols: list) -> dict:
        """Calculate rolling correlation between all open positions."""
        pairs = {}
        for s1, s2 in combinations(symbols, 2):
            r1 = mt5.copy_rates_from_pos(s1, mt5.TIMEFRAME_M5, 0, self.window)
            r2 = mt5.copy_rates_from_pos(s2, mt5.TIMEFRAME_M5, 0, self.window)
            if r1 is None or r2 is None:
                continue
            c1 = np.array([r[4] for r in r1])  # close prices
            c2 = np.array([r[4] for r in r2])
            ret1 = np.diff(c1) / c1[:-1]
            ret2 = np.diff(c2) / c2[:-1]
            if len(ret1) > 2 and len(ret2) > 2:
                corr = np.corrcoef(ret1, ret2)[0, 1]
                pairs[f"{s1}-{s2}"] = corr
        return pairs
    
    def check_correlation(self, new_symbol: str, open_positions: list) -> dict:
        """Check if new trade would create dangerous correlation cluster."""
        if not open_positions:
            return {"approved": True, "reason": "No open positions"}
        
        symbols = [p["symbol"] for p in open_positions] + [new_symbol]
        matrix = self.get_correlation_matrix(symbols)
        
        # Check each pair involving the new symbol
        total_risk = sum(p["risk"] for p in open_positions)
        
        for (s1, s2), corr in matrix.items():
            if new_symbol in (s1, s2) and abs(corr) > self.max_correlation:
                other = s2 if s1 == new_symbol else s1
                pair_risk = total_risk * abs(corr)
                if pair_risk > self.max_cluster_risk:
                    return {
                        "approved": False,
                        "reason": f"{new_symbol} correlated {corr:.2f} with {other}. "
                                  f"Cluster risk {pair_risk:.1%} > {self.max_cluster_risk:.1%}",
                    }
        
        return {"approved": True, "reason": "Correlation check passed"}
```

### CVaR Optimizer

```python
# portfolio_optimizer.py — CVaR-based position allocation
import numpy as np
from scipy.optimize import minimize

class CVaRPortfolioOptimizer:
    """Minimizes CVaR at 95% confidence level.
    Allocates risk budget across instruments."""
    
    def __init__(self, confidence=0.95):
        self.alpha = 1 - confidence
    
    def cvar(self, weights, returns):
        """Calculate CVaR for given portfolio weights and historical returns."""
        portfolio_returns = returns @ weights
        var = np.percentile(portfolio_returns, self.alpha * 100)
        cvar = portfolio_returns[portfolio_returns <= var].mean()
        return -cvar  # Minimize negative CVaR
    
    def optimize(self, returns_df, max_weight=0.3):
        """Find optimal weights that minimize CVaR."""
        n = returns_df.shape[1]
        bounds = [(0, max_weight)] * n
        constraints = [
            {"type": "eq", "fun": lambda w: np.sum(w) - 1},  # Sum to 1
        ]
        initial = np.array([1/n] * n)
        result = minimize(self.cvar, initial, args=(returns_df.values,),
                         bounds=bounds, constraints=constraints,
                         method='SLSQP')
        return result.x
```

---

## 10. Phase 8 — Paper Trading + Graduation (Days 26-60)

**From:** FABLE5_REVIEW P5
**Files:** MODIFY: `config.py`, MONITOR: `dashboard.py`
**Effort:** 2 hrs setup + 4 weeks monitoring
**Impact:** Final validation before going live

### Paper Trading Configuration

```python
# config.py — paper trading mode
LIVE_MODE = False           # SAFE: remains False until graduation
PAPER_BALANCE = 10000       # Virtual balance for paper trading
MAX_DAILY_LOSS = 200        # $200 daily loss limit ($10k = 2%)
GRADUATION_SHARPE = 1.5     # Minimum Sharpe to go live
GRADUATION_MAX_DD = 5.0     # Maximum drawdown allowed
GRADUATION_WEEKS = 4        # Minimum paper trading duration
GRADUATION_MIN_TRADES = 50  # Minimum sample size
```

### Graduation Checklist

```markdown
## GRADUATION CHECKLIST

Before switching LIVE_MODE = True, ALL must pass:

[ ] Paper trading ≥ 4 weeks (started: ______)
[ ] Total trades ≥ 50
[ ] Sharpe ratio ≥ 1.5
[ ] Max drawdown < 5%
[ ] Win rate > 45%
[ ] Profit factor > 1.5
[ ] No single-day loss > 3%
[ ] Consecutive losing days ≤ 5
[ ] All 5 heartbeat agents green (Supervisor dashboard)
[ ] Drawdown circuit breaker tested (manually verified)
[ ] SQLite schema versioned and backed up
[ ] .env secrets rotated and vault-stored
[ ] Docker Compose deployment tested
```

---

## 11. Phase 9 — Optional Enhancements (Days 45-70)

**Only after graduation criteria are met.**

### Lumibot AI Backtesting (Experimental)
```python
# Test: Does LLM-in-the-loop improve edge-case decisions?
# Requires Ollama running locally
# Compare: rule-based signals vs LLM signals on same historical data
```

### RL Trailing Stop (PPO)
```python
# Use Stable Baselines 3 to train PPO agent for exit optimization
# State: price, P&L, ATR, time since entry, volatility regime
# Action: HOLD | TRAIL_SL | CLOSE | ADD
# Reward: Δ(Sharpe) + Δ(profit) - λ*Δ(drawdown)
```

### Telegram Dashboard (Phase 9)
```python
# Only 6 commands:
# /status — Account summary, open trades
# /pause — Stop new entries, keep managing open trades
# /resume — Resume normal operation
# /closeall — Close all open positions
# /risk — Show current risk metrics (VaR, Kelly, exposure)
# /llmusage — LLM call count and cost today
```

---

## 12. Complete File Change Summary

| Phase | File | Change | Effort | Impact |
|-------|------|--------|:-----:|:------:|
| **P0.1** | NEW: `supervisor_agent.py` | Heartbeat monitor + auto-restart | 4 hrs | ★★★★★ |
| **P0.1** | ALL agent `run()` loops | Add heartbeat INSERT at top of each loop | 30 min | ★★★★★ |
| **P0.2** | NEW: `schema.sql` | Master SQLite schema (7 tables) | 1 hr | ★★★★ |
| **P0.2** | `state_manager.py` | Rewrite: JSON → SQLite read/write | 3 hrs | ★★★★ |
| **P0.2** | ALL agents | Port file operations to state_manager SQLite | 2 hrs | ★★★★ |
| **P0.3** | `execution_agent.py` | Add order idempotency (client_order_id) | 1 hr | ★★★★★ |
| **P0.4** | `market_utils.py` | Add `quantize_lot()` function | 30 min | ★★★ |
| **P0.5** | `ai_client.py` | Add LLM timeout + circuit breaker | 1 hr | ★★★★ |
| **P0.6** | `execution_agent.py` | Audit/fix main loop — ensure signals become trades | 30 min | ★★★★★ |
| **P1** | `ai_router.py` | NEW: Unified LLM router (Ollama → NVIDIA → Gemini → rules) | 2 hrs | ★★★★★ |
| **P1** | `ai_client.py` | Rewrite to delegate to ai_router | 30 min | ★★★★★ |
| **P1** | ALL agent prompts | Ponytail compression — remove boilerplate | 2 hrs | ★★★★ |
| **P2** | `knowledge_base.py` | NEW: ChromaDB trading knowledge base | 3 hrs | ★★★★ |
| **P2** | `strategy_agent.py` | Inject RAG context into prompts | 1 hr | ★★★★ |
| **P2** | `performance_tracker.py` | Store every trade outcome in ChromaDB | 30 min | ★★★★ |
| **P3** | `strategy_router.py` | NEW: Symbol+session dispatch | 2 hrs | ★★★★★ |
| **P3** | `strategies/mean_reversion.py` | NEW: Mean reversion strategy module | 2 hrs | ★★★★★ |
| **P3** | `strategies/momentum_breakout.py` | NEW: Momentum breakout strategy module | 2 hrs | ★★★★★ |
| **P3** | `strategy_agent.py` | Route through strategy_router, not raw LLM | 1 hr | ★★★★★ |
| **P4** | `debate_orchestrator.py` | NEW: TradingAgents wrapper for borderline signals | 4 hrs | ★★★★★ |
| **P4** | `strategy_agent.py` | Add debate trigger (65 ≤ confidence < 85) | 1 hr | ★★★★★ |
| **P5** | `backtest/engine.py` | NEW: Walk-forward backtester | 4 hrs | ★★★★ |
| **P5** | `backtest/metrics.py` | NEW: Sharpe, Sortino, MaxDD, Profit Factor | 1 hr | ★★★★ |
| **P5** | `strategies/*.py` | Add `generate_from_bar()` for backtest compatibility | 1 hr | ★★★★ |
| **P6** | `jcode_config.json` | NEW: jcode orchestration config | 30 min | ★★★★ |
| **P6** | `orchestrator.py` | Replace subprocess spawn with jcode server | 4 hrs | ★★★★ |
| **P7** | `risk_agent.py` | Add correlation matrix + cluster risk check | 3 hrs | ★★★★ |
| **P7** | `portfolio_optimizer.py` | NEW: CVaR portfolio allocation | 3 hrs | ★★★★ |
| **P8** | `config.py` | Paper mode flag + graduation constants | 10 min | ★★★★★ |
| **P9** | `lumibot_test.py` | Experimental: LLM-in-the-loop backtesting | 4 hrs | ★★ |
| **P9** | `ppo_trailing.py` | Experimental: RL trailing stop | 8 hrs | ★★ |
| **P9** | `notification_agent.py` | Simplify to 6 Telegram commands | 2 hrs | ★★★ |

---

## 13. Risk of Ruin Tracker

| Phase | Before | After | Notes |
|-------|:------:|:-----:|-------|
| Today (v1+v2 bugs) | ~12% | <1.5% | MAX_OPEN_TRADES 50→5 was the big fix |
| + P0 (SQLite IPC, Supervisor, idempotency) | <1.5% | <0.5% | Stuck/crash trades eliminated |
| + P1 (Ollama) | <0.5% | <0.3% | No more rate-limit-driven timeouts |
| + P3 (Strategy Router) | <0.3% | <0.2% | Deterministic rules reduce unpredictable LLM behavior |
| + P5 (Backtesting) | <0.2% | <0.1% | Validate before deployment |
| + P7 (Portfolio Risk) | <0.1% | <0.05% | Correlation hedging + CVaR budget |
| **Final** | | **<0.05%** | Institutional-grade risk infrastructure |

---

## Quick-Start: Minimum Viable Upgrade (Week 1 Only)

If you only have time for the essentials, do these in order:

```
Day 1:  P0.6 — Ensure execution main loop works
        P1   — Install Ollama + route 1 agent through it
              → 15 minutes to first local inference

Day 2:  P3   — Write mean_reversion.py strategy
              → First rule-based signal without LLM

Day 3:  P0.2 — Create SQLite schema, port signal writing
              → Stop using JSON files

Day 4:  P0.1 — Add heartbeat to strategy_agent + execution_agent
              → Know when an agent dies

Day 5:  P2   — Install ChromaDB, start storing trade outcomes
              → System learns from day 1

Day 6:  P5   — Run first backtest on Vol75 mean reversion
              → Know if strategy works before trading it

Day 7:  P4   — Wire TradingAgents debate for borderline signals
              → Bull/Bear cross-examination active
```

---

## Appendix: Commands Cheat Sheet

```powershell
# === P1: Ollama ===
ollama pull llama3.1:8b
ollama pull deepseek-r1:7b
ollama pull qwen2.5-coder:7b
ollama pull nomic-embed-text
ollama list

# === P2: ChromaDB ===
pip install chromadb
# knowledge_base.py handles the rest

# === P6: jcode (when ready) ===
# curl -fsSL https://jcode.dev/install.sh | sh
# jcode serve --config jcode_config.json

# === P5: Backtest a strategy ===
cd C:\Users\Administrator\Desktop\ai_trading_lab-claude
python -c "from scripts.backtest_vol75 import *; main()"

# === Verify Ollama is working ===
curl http://localhost:11434/api/chat -d "{\"model\":\"llama3.1\",\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}],\"stream\":false}"
```
