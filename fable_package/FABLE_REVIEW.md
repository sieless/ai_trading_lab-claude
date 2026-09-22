# AGI Trading Lab — Code Review Package

**Author:** sieless  
**Reviewer:** Fable  
**System:** Multi-Agent AI Trading Bot for MetaTrader 5 (Deriv broker)  

---

## 1. System Overview

11 concurrent Python agents orchestrated as subprocesses, communicating via JSON files with `filelock` + SQLite WAL-mode database:

| Agent | File | Responsibility |
|---|---|---|
| **SessionAgent** | `session_agent.py` | Detects market session (Sydney/Tokyo/London/NY/Weekend) every 60s |
| **DataAgent** | `data_agent.py` | MT5 price feed, account info (60s interval) |
| **DerivAgent** | `deriv_agent.py` | Deriv WebSocket API for synthetic indices (24/7) |
| **NewsAgent** | `news_agent.py` | Fetches headlines, LLM-scores sentiment/impact (1hr interval) |
| **FearGreedAgent** | `fear_greed_agent.py` | Crypto Fear & Greed Index (10min interval) |
| **StrategyAgent** | `strategy_agent.py` | Gemini 2.5 Flash generates structured trading signals |
| **RiskAgent** | `risk_agent.py` | Validates signals against 7 risk checks, computes lot size |
| **ExecutionAgent** | `execution_agent.py` | Places trades on MT5, trailing stop management |
| **MetaEvaluationAgent** | `meta_evaluation_agent.py` | Self-reflection: adjusts confidence/lot per session (5min) |
| **PerformanceTracker** | `performance_tracker.py` | Win-rate analysis, daily summary (15s polling, 4hr deep reflection) |
| **NotificationAgent** | `notification_agent.py` | Telegram alerts for approvals/rejections/targets |

**Orchestrator** (`orchestrator.py`): Launches all 11 agents, renders a live TUI dashboard.

---

## 2. Key Design Decisions & Trade-offs

### 2.1 Multi-Process Over Multi-Thread
**Chosen:** `subprocess.Popen` with per-agent daemon threads for stdout streaming.  
**Why:** MT5 Python API is not thread-safe; subprocess isolation prevents GIL contention.  
**Trade-off:** IPC via JSON files + filelock is slow (~50ms per read/write). SQLite WAL-mode partially mitigates this (Phase 3).

### 2.2 JSON File Bus vs SQLite
**Current:** Hybrid — Phase 1 agents use JSON+filelock; Phase 3/4 agents (state_manager) use SQLite WAL.  
**Problem:** No migration path. NewsAgent, FearGreedAgent, SessionAgent still write JSON files. StrategyAgent writes `latest_signal.json`, RiskAgent writes `risk_decision.json` — all via filelock.  
**This is brittle:** 11 agents contending for ~15 JSON files with filelock timeouts. Sporadic `ConnectionRefusedError` from filelock under concurrent load.

### 2.3 LLM Dependency
**Every agent** makes Gemini 2.5 Flash calls: NewsAgent (1/hr), StrategyAgent (every 60s per symbol), MetaEvaluationAgent (every 5min).  
**Risk:** 429 rate limits, cost scaling, API key exposure (hardcoded in config.py).  
**API Token Bucket** in StrategyAgent (lines 300-311) skips LLM calls on neutral RSI+trend — but this is a heuristic, not a real rate limiter.

### 2.4 Pydantic Structured Output
**Good:** Gemini response constrained to `TradingSignal`, `NewsAnalysis`, `MetaReflection` Pydantic schemas.  
**Bad:** StrategyAgent parses with `json.loads()` instead of `TradingSignal.model_validate_json()`. NewsAgent uses `model_validate_json()` correctly — inconsistency.

### 2.5 Session-Based Strategy Switching
Elegant design — `session_manager.py` maps UTC hour → session name → strategy config (timeframe, TP/SL, lot multiplier, min confidence). MetaEvaluationAgent can override config per session via `self_reflection.json`.  
**Risk:** No transaction isolation — MetaEvaluationAgent overwrites while SessionAgent reads. Config could be stale/mid-update.

### 2.6 Watchful Eye (ExecutionAgent trailing stop)
Lines 72-124 in `execution_agent.py`. MT5's `trail_distance` computed as `max(100, stops_level + 10) * point`. MT5 `stops_level` is in points, so multiplying by `point` converts to price. This works but is aggressive — trail happens every ~5s loop iteration. On 1-minute charts this could trigger excessive `TRADE_ACTION_SLTP` calls.

---

## 3. Security Concerns (HARDCODED)

**CRITICAL:** `config.py` has live API keys with fallback defaults:

```python
GEMINI_API_KEY      = os.getenv("GEMINI_API_KEY", "AIzaSyCj1X9bLHqkeJzRfVuKKuZZGyX2K-OY_tU")
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "8669672875:AAG07IxIoFs0h6EoC6nhS1WSdzTFq4Q28lA")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "923378494")
DERIV_API_TOKEN     = os.getenv("DERIV_API_TOKEN", "zDMwenbMfzPP3kJ")
NEWS_API_KEY        = os.getenv("NEWS_API_KEY", "f12ae2d7eae4445d8c748a699fb56e17")
```

These are committed in the git repo. The `.gitignore` excludes `config.py` but the file exists with live values. The author should:
1. Rotate all keys immediately
2. Use `.env` file or a secrets manager
3. Remove hardcoded defaults

---

## 4. Architectural Issues

### 4.1 Circular / Redundant IPC
- `chat_log.json` is read/written by 9 agents independently
- `open_trades.json` is written by ExecutionAgent, read by RiskAgent
- `session_data.json` is written by SessionAgent, read by StrategyAgent & RiskAgent
- No message bus, no event system, no ordering guarantees

### 4.2 Mixed Database Access
- `state_manager.py` manages SQLite but is only used by `execution_agent.py` and `strategy_agent.py`
- Other agents bypass it and use JSON files directly
- This leads to inconsistent state — e.g., `risk_decision.json` and SQLite `state` table may diverge

### 4.3 Error Propagation
- Agents catch broad `Exception` and `time.sleep(10)` — errors are swallowed, not propagated
- Orchestrator has no health-check heartbeat — if an agent dies silently, the dashboard still shows `RUNNING` for up to 15s (the polling interval)

### 4.4 Startup Race Condition
- Orchestrator starts all agents sequentially with `time.sleep(5)` between
- NotificationAgent waits 20s before first action
- But no agent waits for its dependencies (e.g., StrategyAgent reads `session_data.json` — if SessionAgent hasn't written yet, it defaults silently)

---

## 5. Code Quality Observations

### 5.1 Good
- Pydantic structured output for LLM calls (correct schema enforcement)
- FileLock usage (consistent pattern, prevents JSON corruption)
- Session Manager abstraction (clean separation of market hours from logic)
- `market_utils.py` — proper ATR calculation, professional lot sizing via tick value
- Dual-engine prompt branching (micro-scalp ignores news, macro-swing respects it)

### 5.2 Needs Improvement
- **No tests** — zero unit/integration tests
- **No type hints** on function signatures (except Pydantic models)
- **Magic numbers everywhere** — e.g., `MAX_SAME_DIRECTION_PER_SYMBOL = 2`, `STALE_SIGNAL_THRESHOLD_PCT = 0.3`, `stops_level + 10`, `stops_level + 2` all hardcoded
- **Duplicated code** — `read_chat()` / `post_to_chat()` implemented identically in 9 files
- **`ask_gemini()` in strategy_agent.py:227-237** — uses `response.text` then `json.loads()` instead of Pydantic `.model_validate_json()`
- **`orchestrator.py:106-116`** — sparkline generates fine but `generate_sparkline` uses list addition for strings (`chars[idx]` works but `spark += chars[idx]` accumulates one char at a time)
- **`execution_agent.py:113`** — boolean logic: `sl == 0 or current_price > pos.price_open + trail_distance` — the `sl == 0` check means if SL hasn't been set yet, trailing starts immediately regardless of profit. Could trail into a loss.

---

## 6. Specific Bugs & Edge Cases

1. **`session_manager.py:160`** — `in_sydney` condition `hour >= 21 or hour < 6` — on Sunday before Sydney open (UTC < 21), the weekend check at line 158 catches it first. But `is_sunday_before_open = (weekday == 6 and hour_utc < 21)` — this is correct. However, on Friday when hour >= 21, `is_saturday` is false (weekday == 4) so it falls through to Sydney session. On Friday after 21:00 UTC, forex is actually closed — should map to WEEKEND.

2. **`market_utils.py:89`** — `get_market_summary` uses `df.iloc[-2]` for the last *closed* candle. But on a very fast timeframe like M1 with low latency, `df.iloc[-2]` may be the currently forming candle on some brokers. Should use a volume check or `time` delta.

3. **`fear_greed_agent.py:223-233`** — imports `traceback` at module bottom, reconfigures stdout encoding. The `sys.stdout.reconfigure` call could fail on some environments (already handled with `hasattr` check).

4. **`notification_agent.py`** — no filelock on `read_chat()`, but all other agents use filelock. This is a race condition source.

5. **`performance_tracker.py:100-104`** — writes to `self_reflection.json` which MetaEvaluationAgent also writes to. Two agents overwriting the same file with different schemas (`MetaReflection` vs `{"reflection": text, "stats": ...}`).

6. **`orchestrator.py:430-434`** — `os.system("cls")` empties the console before each refresh. This means any error output from agents between refreshes is lost.

---

## 7. Suggested Improvements (Priority Order)

### P0 — Security
- Rotate all hardcoded API keys immediately
- Move to `.env` file with `python-dotenv`
- Add `config.py` to `.gitignore` (already done, but committed file persists in history)

### P1 — Reliability
- Replace JSON+Filelock IPC with a single SQLite (WAL) database for all state. Eliminate redundant `read_*()`/`save_*()` patterns.
- Add agent health-check heartbeat to orchestrator (timestamped `agent_heartbeat` table)
- Add graceful degradation — if Gemini is down, fall back to technical-only signals

### P2 — Testability
- Add `pytest` with mocked MT5, Gemini, and WebSocket
- Isolate agent logic from I/O (dependency injection for file/db access)
- Test session boundary logic (especially Friday >21 UTC edge case)

### P3 — Performance
- Cache expensive computations (ATR, moving averages are recalculated every 60s)
- Rate-limit Gemini calls with a proper token bucket or exponential backoff
- Reduce dashboard refresh interval on orchestrator (15s → 5s)

### P4 — Maintainability
- Extract `read_chat()`/`post_to_chat()` to a shared `chat_utils.py`
- Add type hints to all public functions
- Replace magic numbers with named constants
- Add logging via `logging` module instead of `print()` (for structured log analysis)

---

## 8. Files to Review (in order of importance)

| File | Lines | Review Focus |
|---|---|---|
| `config.py` | 126 | API key exposure, configuration design |
| `strategy_agent.py` | 352 | Core LLM prompt engineering, API token bucket |
| `risk_agent.py` | 282 | Risk validation logic, golden trade multiplier |
| `execution_agent.py` | 379 | MT5 trade placement, trailing stop, burst trading |
| `session_manager.py` | 298 | Session detection, meta-reflection application |
| `state_manager.py` | 154 | SQLite schema, telemetry logging |
| `market_utils.py` | 185 | Technical indicators, lot sizing |
| `meta_evaluation_agent.py` | 167 | LLM-based self-modification |
| `news_agent.py` | 156 | LLM RAG for news sentiment |
| `orchestrator.py` | 449 | Multi-process management, dashboard |
| `performance_tracker.py` | 196 | Self-reflection, daily targets |
| `notification_agent.py` | 219 | Telegram alerts |
| `fear_greed_agent.py` | 233 | Market sentiment adapter |
| `data_agent.py` | 149 | MT5 data feed |
| `session_agent.py` | 105 | Session watcher |
| `deriv_agent.py` | 231 | WebSocket synthetic data |
| `phone_monitor.py` | 351 | Mobile companion app |

---

## 9. How to Run

```bash
pip install -r requirements.txt

# Option A: Full system
python orchestrator.py

# Option B: Individual agent (for testing)
python strategy_agent.py

# Option C: Phone monitor (Android via Pydroid 3)
python phone_monitor.py
```

Prerequisites: MetaTrader 5 installed and logged into a Deriv demo account.

---

## 10. Project Structure (as committed)

```
ai_trading_lab-claude/
├── agents/                 # Empty (future agent plugins?)
├── logs/
│   ├── daily_archive/
│   ├── daily_summary.json
│   └── trades.log
├── project/               # Empty
├── research/              # Empty
├── AGI_Phone_Monitor_Guide.docx
├── *.py                   # 17 Python files (agents + utilities)
├── *.json                 # Runtime state files (not committed)
└── agi_state.db           # SQLite database (runtime)
```
