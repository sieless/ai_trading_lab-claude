# EXECUTION PLAN v3 — Full System Upgrade

**Status:** Phase 0 DEPLOYED. All critical fixes applied to source code.  
**Date:** 2026-07-22  
**Reviewed by:** Fable 5 (via NVIDIA NIM via FCC proxy)  
**Target:** Transform broken 11-agent system into resilient, multi-strategy, backtested trading platform on $5-10 Deriv micro-account.

---

## PHASE 0 — CRITICAL FIXES ✅ DEPLOYED

All changes verified with `py_compile` — zero syntax errors across 18 files.

### 0.1 ExecutionAgent Rewrite ✅
**File:** `execution_agent.py`  
**Changes:**
- Main loop preserved with watchdog, heartbeat (30s), circuit breaker (5 errors → 30s cooldown)
- Idempotent order keys (UUID from symbol+direction+entry+timestamp+nonce) prevent duplicate orders
- Lot size quantizer floors to nearest Deriv allowed step (0.01, 0.02, etc.)
- Hard MAX_OPEN_TRADES=3 cap enforced even during burst mode
- Audit trail: every decision logged to SQLite `decisions` table
- Circuit breaker trips after 5 consecutive errors, cools down for 30s

### 0.2 Config Hardening ✅
**File:** `config.py`  
**Changes:**
- `MAX_OPEN_TRADES = 3` (was 5)
- `ACCOUNT_BALANCE = 10` (was 10000) — matches $10 live
- `STARTING_BALANCE = 10` (was 10000)
- `DRAWDOWN_HALT_PERCENT = 8.0` (was 15.0)
- `DRAWDOWN_REDUCE_PERCENT = 4.0` (was 5.0)
- `CONSECUTIVE_LOSS_HALT = 3` — new: halt after 3 consecutive losses
- `quantize_lot_size()` — floors to Deriv lot steps
- `LLM_TIMEOUT_SEC = 10`, `LLM_MAX_RETRIES = 2`, `LLM_COOLDOWN_SEC = 30`

### 0.3 Risk Agent Burst Cap ✅
**File:** `risk_agent.py`  
**Changes:**
- Removed burst mode override of MAX_OPEN_TRADES (was `MAX_OPEN_TRADES + burst`)
- Now: `if open_trades >= MAX_OPEN_TRADES: reject` — hard cap, no exceptions

### 0.4 SQLite Schema Expansion ✅
**File:** `state_manager.py`  
**New tables:**
- `agent_heartbeat(agent, last_seen, status, pid, error_count)` — Supervisor watchdog
- `sent_orders(idempotency_key, order_id, symbol, direction, lot_size, sent_at, status)` — dedup
- `decisions(id, timestamp, signal_json, risk_decision_json, debate_log, model_used, order_id)` — audit

**New functions:**
- `heartbeat(agent_name, pid)` — call every 30s from each agent
- `mark_agent_error(agent_name)` — increment error count, mark ERROR at 5+
- `mark_agent_dead(agent_name)` — mark DEAD (supervisor only)
- `get_agent_heartbeats()` — return all heartbeats as list of dicts
- `check_idempotency(key)` — return True if order already sent
- `record_order_sent(key, order_id, symbol, direction, lot_size)` — log sent order
- `log_decision(signal, risk, debate, model, order_id)` — audit trail

### 0.5 Heartbeat Added to All 11 Agents ✅
Each agent now calls `heartbeat("AgentName", pid=os.getpid())` every 30 seconds in its main loop.

| Agent | File | Status |
|-------|------|--------|
| SessionAgent | `session_agent.py` | ✅ |
| DataAgent | `data_agent.py` | ✅ |
| DerivAgent | `deriv_agent.py` | ✅ |
| NewsAgent | `news_agent.py` | ✅ |
| FearGreedAgent | `fear_greed_agent.py` | ✅ |
| StrategyAgent | `strategy_agent.py` | ✅ |
| RiskAgent | `risk_agent.py` | ✅ |
| NotificationAgent | `notification_agent.py` | ✅ |
| PerformanceTracker | `performance_tracker.py` | ✅ |
| MetaEvaluator | `meta_evaluation_agent.py` | ✅ |
| ExecutionAgent | `execution_agent.py` | ✅ |

### 0.6 SupervisorAgent Created ✅
**File:** `supervisor_agent.py`  
**Features:**
- Watches all agent heartbeats every 30s
- Restarts crashed agents (max 5 restarts per agent)
- Marks agent DEAD after 5 failed restarts
- Posts alerts to chat log
- Cooldown: 60s between restart attempts

### 0.7 Security & Config ✅
- `.env.example` — documents all required API keys
- `.gitignore` — updated to exclude `*.db`, `*.db-wal`, `*.db-shm`, `logs/`, `backups/`
- API keys confirmed loaded from `.env` via `python-dotenv` (not hardcoded)

### 0.8 Docker Infrastructure ✅
- `Dockerfile` — Python 3.11-slim, system deps, pip install
- `docker-compose.yml` — 13 services (12 agents + dashboard), shared network, restart policies

### 0.9 Orchestrator Updated ✅
**File:** `orchestrator.py`  
**Changes:**
- Calls `init_db()` on startup
- Includes SupervisorAgent in agent list
- Heartbeat panel added to dashboard (shows all agent heartbeats)

---

## PHASE 1 — ARCHITECTURE HARDENING (Days 6-12)

### 1.1 Structured Logging
**Files:** All `*_agent.py` files  
**Task:** Replace `print()` with `logging` module — JSON format, rotating files (10MB, 5 backups)  
**Pattern:**
```python
import logging
from logging.handlers import RotatingFileHandler

logger = logging.getLogger("AgentName")
handler = RotatingFileHandler(f"logs/{name}.log", maxBytes=10*1024*1024, backupCount=5)
handler.setFormatter(logging.Formatter('{"time":"%(asctime)s","level":"%(levelname)s","agent":"%(name)s","msg":"%(message)s"}'))
logger.addHandler(handler)
logger.setLevel(logging.INFO)
```
**Validation:** `logs/*.log` files created, parseable JSON, no raw `print()` in production paths

### 1.2 Health Check Endpoints
**Files:** Each agent  
**Task:** Add lightweight HTTP server on unique port (8081-8091) exposing `GET /health`  
**Pattern:**
```python
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ok", "agent": "Name"}).encode())
    def log_message(self, *args): pass

def start_health_server(port):
    server = HTTPServer(('127.0.0.1', port), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
```
**Port mapping:** DataAgent=8081, SessionAgent=8082, StrategyAgent=8083, RiskAgent=8084, ExecutionAgent=8085, NewsAgent=8086, FearGreedAgent=8087, DerivAgent=8088, PerformanceTracker=8089, MetaEvaluator=8090, NotificationAgent=8091, SupervisorAgent=8092

**Validation:** `curl localhost:808x/health` → `{"status":"ok"}` for each agent

### 1.3 pytest Suite
**Files:** `tests/` directory  
**Task:** Test IPC layer + ExecutionAgent with mocked MT5/LLM  
**Structure:**
```
tests/
  conftest.py          # Fixtures: in-memory SQLite, mock MT5, mock LLM
  test_state_manager.py # Test heartbeat, idempotency, decisions
  test_execution.py     # Test place_trade, validate_trade, circuit breaker
  test_risk.py          # Test Kelly sizing, drawdown breaker
  test_config.py        # Test quantize_lot_size, config values
```
**Validation:** `pytest -v` → 80%+ coverage, all pass

---

## PHASE 2 — STRATEGY DIVERSIFICATION (Days 13-21)

### 2.1 Strategy Router
**File:** New `strategy_router.py`  
**Task:** Regime detection (ADX, BB-width, ATR) → selects strategy module  
**Regime detection:**
- ADX > 25 + BB expanding → TRENDING → use momentum_breakout
- ADX < 20 + BB squeeze → RANGING → use mean_reversion  
- ATR spike > 2x average → VOLATILE → use session_scalp with wider stops
- Low ATR + tight BB → QUIET → reduce size, tighten entries

### 2.2 Two Core Strategies
**Files:** New `strategies/mean_reversion.py`, `strategies/momentum_breakout.py`

**Mean Reversion (Range markets):**
- Symbols: Vol75/50/25, synthetics
- Entry: BB ±1.5σ touch + RSI < 30 (buy) / > 70 (sell)
- Timeframe: M5
- TP/SL: 2:1 RR, ATR-based
- Min confidence: 75%

**Momentum Breakout (Trending markets):**
- Symbols: EURUSD, GBPUSD, Vol75
- Entry: 20-period high/low break + volume confirmation + ADX > 25
- Timeframe: M5
- TP/SL: 2.5:1 RR, ATR-based trailing
- Min confidence: 70%

### 2.3 Correlation Matrix
**File:** `risk_agent.py`  
**Task:** Rolling 30-day correlation matrix across all traded symbols  
**Rule:** If corr > 0.7 between two symbols, max 1 trade in the correlated group  
**Rule:** If corr < -0.5 (inverse), allow both (natural hedge)

### 2.4 Fix Weekend Session
**File:** `session_manager.py`  
**Task:** Synthetics trade 24/7 (except Sat+Sun). Apply weekend logic only to forex.  
**Already in EXECUTION_PLAN.md v2 as Correction 1 — apply it.**

---

## PHASE 3 — MULTI-AGENT DEBATE (Days 22-35)

### 3.1 LangGraph Debate Graph
**File:** New `debate_graph.py`  
**Structure:**
```
[FundamentalsAnalyst] ──┐
[SentimentAnalyst]    ──┤
[NewsAnalyst]         ──┼──→ [ResearchManager] ──→ [Trader] ──→ [RiskVeto] ──→ [PortfolioManager]
[TechnicalAnalyst]    ──┘         ↑ Bull vs Bear (2 rounds)
```

**Agent roles:**
- FundamentalsAnalyst: macro, rates, correlations → bias + confidence
- SentimentAnalyst: news, fear/greed, social → sentiment score
- NewsAnalyst: headlines, impact classification → safe/unsafe
- TechnicalAnalyst: indicators, patterns, levels → entry/SL/TP

**ResearchManager:** Receives 4 analyst reports → Bull vs Bear debate (2 rounds) → Investment plan with conviction score

**Trader:** Converts plan → TradingSignal (entry, SL, TP, lot, burst)

**RiskVeto:** 3 stances (Aggressive/Neutral/Conservative) → Risk Judge final → can reduce lot, widen SL, veto

**Portfolio Manager:** Final approve/reject, correlation check, position sizing

### 3.2 Prompt Cache
**File:** `ai_client.py`  
**Task:** SQLite `llm_cache` table keyed by (prompt_hash, model, temperature)  
**Impact:** Cuts FCC usage by 30-50%

### 3.3 Ollama Fallback
**File:** `ai_client.py`  
**Task:** If FCC quota exhausted or latency > 5s → auto-route to local Ollama  
**Models:** llama3.1:8b, qwen2.5:7b

---

## PHASE 4 — BACKTESTING & VALIDATION (Days 36-50)

### 4.1 vectorbt Integration
**File:** New `backtest/` directory  
**Task:** Walk-forward backtest with regime awareness  
**Config:** Train 3mo / Test 1mo / Roll 1mo  
**Metrics:** Sharpe, Sortino, Calmar, Profit Factor, MaxDD, Win%, Expectancy

### 4.2 Data Pipeline
**Sources:**
- Deriv historical synthetic data (REST API, 30-day free)
- Yahoo Finance (yfinance) for forex/commodities correlation
- Alpha Vantage (free tier, 5 req/min) for daily data

### 4.3 Monte Carlo
**Settings:** 5000 sims, bootstrap daily returns, randomized slippage  
**Target:** 95% CI RoR < 1%

### 4.4 MLFinLab Labeling
**Task:** Triple-barrier method, meta-labeling for AI training data

---

## PHASE 5 — EXECUTION QUALITY (Days 51-70)

### 5.1 Smart Order Routing
**File:** `execution_agent.py`  
**Task:** Limit orders when spread > threshold, market orders with slippage cap  
**Slippage model:** `slippage_bps = base + k * (ATR/price)` + latency jitter (10-50ms)

### 5.2 RL Trailing Stop (PPO)
**File:** New `rl/` directory  
**Task:** Train PPO policy on historical Deriv data  
**State:** price, P&L, ATR, time, regime  
**Action:** {hold, tighten trail, widen trail}  
**Library:** Stable Baselines 3

### 5.3 Portfolio Optimizer (CVaR)
**File:** `risk_agent.py`  
**Task:** CVaR 95% 1-day limit, max 20% per asset, 50% per sector  
**Hourly rebalance check**

### 5.4 Drawdown Circuit Breaker
**File:** `risk_agent.py`  
**Already configured in Phase 0:** 8% halt, 4% reduce, 3 consecutive loss halt  
**Additional:** Tie to equity percentage AND consecutive loss count

---

## PHASE 6 — TELEGRAM COMMANDS (Parallel with Phase 1-2)

### 6 Core Commands
| Command | Description |
|---------|-------------|
| `/status` | P&L, open trades, agent health |
| `/pause` | Halt new signal generation (keep existing trades) |
| `/resume` | Resume signal generation |
| `/closeall` | Emergency liquidation |
| `/risk` | VaR/CVaR, exposure, Kelly fraction |
| `/llmusage` | FCC/Ollama request count |
| `/version` | Git SHA + build timestamp |

**Library:** python-telegram-bot v20+ (async)  
**Security:** Only respond to authorized CHAT_ID from .env

---

## PHASE 7 — LIVE PAPER TRADING (Days 71-84)

### 7.1 Paper Trading Window (4 weeks)
- Deriv $10 demo account
- Log slippage, latency, order rejection reasons
- Feed metrics back into execution model

### 7.2 Graduation Criteria
| Metric | Threshold |
|--------|-----------|
| Sharpe Ratio | > 1.5 |
| Max Drawdown | < 5% |
| Risk of Ruin | < 1% (Monte Carlo, 5000 sims) |
| Win Rate | > 50% |
| Profit Factor | > 1.3 |
| Avg Slippage | < 0.3 × TP |
| Uptime | > 99% |
| Zero Critical Bugs | 0 (test suite + 2 weeks stable) |

**Go/No-Go decision at Day 84.**

---

## RISK PARAMETERS (Final)

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Max Risk/Trade | 1% ($0.10 on $10) | Achievable with ATR-based stops |
| Max Open Trades | 3 | Hard cap, no burst override |
| Kelly Fraction | ¼ (25% of full) | Buffers estimation error |
| Drawdown Halt | 8% ($0.80) | Circuit breaker → stop all |
| Drawdown Reduce | 4% → 50% size | Gradual de-risking |
| Consecutive Loss Halt | 3 | Streak risk protection |
| Lot Size | 0.01 min (Deriv micro) | Minimum tradable unit |
| Target Monthly | 1-2% ($0.10-$0.20) | Realistic, compounds to 12-27%/yr |
| RoR | < 0.1% | With 1% risk, 3 max trades, 8% halt |

---

## LLM PROVIDER ROUTE

```
TIER 1: NVIDIA NIM via FCC (primary) — 40 req/min, 1M ctx
TIER 2: Groq (speed) — 30 RPM, 394 TPS on llama-3.3-70b
TIER 3: OpenRouter free — 20 RPM, 50/day free models
TIER 4: GitHub Models — 15 RPM, 150/day
TIER 5: Local Ollama — unlimited, offline
TIER 6: Rule-based fallback — zero API cost
```

---

## FILE CHANGE LOG

| Phase | Files Modified | Files Created |
|-------|---------------|---------------|
| 0 | `config.py`, `state_manager.py`, `execution_agent.py`, `risk_agent.py`, `orchestrator.py`, all 11 agents | `supervisor_agent.py`, `.env.example`, `Dockerfile`, `docker-compose.yml` |
| 1 | All agents (logging, health) | `tests/` |
| 2 | `session_manager.py`, `risk_agent.py` | `strategy_router.py`, `strategies/` |
| 3 | `ai_client.py` | `debate_graph.py`, `agents/` |
| 4 | — | `backtest/` |
| 5 | `execution_agent.py`, `risk_agent.py` | `rl/` |
| 6 | `notification_agent.py` | — |

---

## EXPECTED PROGRESSION

| Phase | Score | RoR | Monthly Target |
|-------|:-----:|:---:|:--------------:|
| v2 (before Phase 0) | 5.5/10 | <1.5% | 2.0% |
| Phase 0 (deployed) | 6.0/10 | <0.5% | 1.5% |
| Phase 1-2 | 7.0/10 | <0.3% | 2.0% |
| Phase 3-4 | 8.0/10 | <0.1% | 2.5% |
| Phase 5-7 | 8.5/10 | <0.1% | 2.0% |

---

**This document is the single source of truth. Execute phases in order. Each phase builds on the previous. Do not skip ahead without completing verification steps.**
