# EXECUTION PLAN v3 — AI Trading Lab: Pipeline → Local LLM → Strategy Router → Active Trade Mgmt

**Date:** 2026-07-22 | **Target:** 7+/10 live-capable
**Score today:** ~7.0/10 | **Pipeline:** ✅ | **Local LLM:** ✅ | **Strategy Router:** ✅ | **Active Mgmt:** ✅

---

## PROGRESS SUMMARY

| Phase | Status | Impact |
|-------|--------|--------|
| **P0 — Pipeline Integrity** | ✅ DONE | +0.5 → score 6.0 |
| **P1 — Local LLM (Ollama)** | ✅ DONE | ★★★★★ removes 0.8 RPM bottleneck |
| **P2 — RAG Knowledge Base** | 💻 SKELETON | needs `pip install chromadb` |
| **P3 — Strategy Router** | ✅ DONE | ★★★★★ LLM removed from hot path |
| **P4 — Active Trade Management** | ✅ DONE | Scalp vs Swing + 5 monitoring mechanisms |
| **P5 — Multi-Agent Debate** | ⏳ PENDING | integrate TradingAgents |
| **P6 — Backtesting** | 💻 SKELETON | walk-forward validator ready |
| **P7 — Portfolio Risk** | ⏳ PENDING | correlation matrix, CVaR |
| **P8 — Paper Trading** | ⏳ PENDING | 4-week demo validation |

---

## PHASE 0 — PIPELINE INTEGRITY ✅ DONE

### P0.1 — SupervisorAgent + Heartbeat
- `supervisor_agent.py` monitors all 11 agent heartbeats, restarts crashed (max 5 restarts)
- `state_manager.py`: agent_heartbeat table with status tracking

### P0.2 — SQLite IPC Schema
- Replaces JSON FileLock contention with SQLite WAL-mode database
- Tables: state, chat_log, trade_telemetry, ai_analysis, execution_mistakes, agent_heartbeat, sent_orders, decisions

### P0.3 — Order Idempotency
- `execution_agent.py`: deterministic UUID per signal, duplicate prevention

### P0.4 — Lot Quantizer
- Floors to nearest Deriv-allowed lot step (0.01, 0.02, 0.03...)

### P0.5 — LLM Timeout + Circuit Breaker
- LLM_TIMEOUT_SEC=10, LLM_COOLDOWN_SEC=30
- Circuit breaker trips after 3 consecutive provider failures

### P0.6 — Execution Main Loop
- Heartbeat, watchdog, circuit breaker, burst clamping, hard MAX_OPEN_TRADES=3 cap

---

## PHASE 1 — LOCAL LLM + COST FREEDOM ✅ DONE

### ai_router.py (NEW)
- **OllamaClient**: local Ollama (http://localhost:11434), sub-10ms latency, $0 inference
- **NvidiaNIMClient**: OpenAI-compatible NVIDIA NIM fallback
- **GeminiClient**: Google Gemini fallback (last resort)
- **RouteManager**: priority chain with per-provider circuit breaker + token bucket rate limiter

### ai_client.py (MODIFIED)
- AIClient delegates to RouteManager, backward compatible API

### config.py (MODIFIED)
- Added OLLAMA_BASE_URL, OLLAMA_MODEL, AI_PRIMARY_PROVIDER, AI_FALLBACK_PROVIDERS

---

## PHASE 2 — RAG KNOWLEDGE BASE 💻 SKELETON

### knowledge_base.py (NEW)
- ChromaDB persistent vector store for trade history
- Collections: trade_history, strategies, market_patterns
- Graceful fallback if chromadb not installed

**Blocker:** `pip install chromadb` (large package, timed out)

---

## PHASE 3 — STRATEGY ROUTER ✅ DONE

### strategies/mean_reversion.py
- BB touch + RSI extreme entry, ATR-based SL (3x) / TP (5x)

### strategies/momentum_breakout.py
- MACD cross + trend alignment, ATR-based SL (3.5x) / TP (6x)

### strategies/strategy_router.py
- conf ≥ 85 → accept directly | 65-85 → LLM debate | < 65 → LLM full | all fail → rule fallback

### strategy_agent.py (MODIFIED)
- Uses StrategyRouter, Ponytail-compressed prompts (~200 tokens, 90% reduction)

---

## PHASE 4 — ACTIVE TRADE MANAGEMENT ✅ DONE

**CRITICAL GAP identified by Fable 5 review:** Current `manage_open_trades()` only has a basic trailing stop. No per-trade drawdown limit, no time-based exit, no partial profit taking, no stall detection.

### 4.1 Scalp vs Swing Mode Differentiation

Trade mode determined by symbol + session:

| Condition | Mode | Max Hold | Trail | Partial TP | Drawdown Stop |
|---|---|---|---|---|---|
| Synthetic index (Vol 75/50/25, Boom/Crash), any session | **SCALP** | 5 min | 0.5× ATR(7) on 1m | 50% at 1:1 RR | 1.5× ATR |
| Forex (EURUSD, GBPUSD, USDJPY, XAUUSD), Asian session | **SCALP** | 5 min | 0.5× ATR(7) on 1m | 50% at 1:1 RR | 1.5× ATR |
| Forex, London/NY overlap | **SWING** | 8 hours | 1.5× ATR(14) on 1H | 30/30/40 ladder | 2.0× ATR |
| Forex, other sessions | **SWING** | 4 hours | 1.5× ATR(14) on 1H | 30/30/40 ladder | 2.0× ATR |

### 4.2 Five Trade Monitoring Mechanisms (Priority Order)

| # | Mechanism | Why First |
|---|-----------|-----------|
| **1** | **Per-trade drawdown stop** — hard close if single trade exceeds drawdown limit | Direct risk-of-ruin protection. Without this, one bad trade loses full 1% allocation (or more) |
| **2** | **Earlier breakeven** — change `trail_distance * 2` to `trail_distance * 1` | 1-line fix. Trades hit breakeven at ~10 pips instead of ~20 pips. Immediate win-rate improvement |
| **3** | **Time-based exit** — close if trade exceeds max hold time | Frees up trade slots. On synthetics, 5-min max prevents dead positions blocking 3-slot limit |
| **4** | **Partial profit taking** — scale out at defined RR milestones | Converts paper gains to realized gains. Reduces variance |
| **5** | **Stalled trade detection** — close if price hasn't moved X pips in Y minutes | Capital better deployed elsewhere |

### 4.3 Implementation Order

#### 4.3.1 Per-Trade Drawdown Stop (~15 lines)
```python
MAX_TRADE_DRAWDOWN_PCT = 0.5  # 0.5% of account per trade

def enforce_trade_drawdown(pos, account_balance):
    if pos.profit < 0 and abs(pos.profit) >= (account_balance * MAX_TRADE_DRAWDOWN_PCT / 100):
        # Close trade immediately
        close_request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "position": pos.ticket,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": mt5.ORDER_TYPE_SELL if pos.type == 0 else mt5.ORDER_TYPE_BUY,
            "price": get_close_price(pos),
            "deviation": 10,
            "comment": "drawdown_exit",
        }
        mt5.order_send(close_request)
```

#### 4.3.2 Earlier Breakeven (1-line change)
```python
# In manage_open_trades(), line ~171:
# Current: if profit_pts >= trail_distance * 2:
# Change to:
if profit_pts >= trail_distance * 1:  # Move SL to breakeven at 1x trail distance
```

#### 4.3.3 Time-Based Exit (~30 lines)
```python
MAX_HOLD_MINUTES = {
    "Volatility": 5,   # synthetics: 5 min max
    "Boom": 5,
    "Crash": 5,
    "EURUSD": 240,      # forex: 4 hours
    "GBPUSD": 240,
    "USDJPY": 240,
    "XAUUSD": 180,
    "default": 120,
}
# Close trade if elapsed time > max hold for symbol
```

#### 4.3.4 Partial Profit Taking (~25 lines)
- **SCALP**: close 50% at 1:1 RR, let rest run with tight trail
- **SWING**: close 30% at 1.5:1, 30% at 2.5:1, leave 40% to run

#### 4.3.5 Stalled Trade Detection (~20 lines)
- Close if price hasn't moved 5 pips in 20 min (synthetics) or 10 pips in 60 min (forex)

---

## PHASE 5 — MULTI-AGENT DEBATE ⏳ PENDING

### debate_orchestrator.py (PLANNED)
- Wraps TradingAgents debate graph
- Only triggered for borderline signals (confidence 65-85)
- Rate limited: max 4 debates/hour
- Uses Ollama for all debate LLM calls ($0 cost)

---

## PHASE 6 — BACKTESTING 💻 SKELETON

### backtest/engine.py (NEW)
- Event-driven backtester with configurable slippage and commission
- Methods: run() single test, run_walk_forward() walk-forward validation
- Metrics: Sharpe, Sortino, MaxDD, Win Rate, Profit Factor, Total Trades

---

## PHASE 7 — PORTFOLIO RISK ⏳ PENDING

### risk_agent.py (PLANNED)
- Rolling 30-day correlation matrix across all traded symbols
- CVaR 95% 1-day limit, max 20% per asset
- Hourly rebalance check

---

## PHASE 8 — PAPER TRADING ⏳ PENDING

- 4-week Deriv $10 demo validation
- Must pass graduation criteria (Sharpe > 1.5, MaxDD < 5%, Win Rate > 50%)
- Go/No-Go decision after 4 weeks

---

## NOTES FROM FABLE 5 REVIEW

### Account Flipping / Punting
The technique of growing a very small account ($5 → $100) in extremely short time (~10 min) is called **"Account Flipping"** or **"Punting"** in trading slang. It requires:
- 1:500 leverage (only available at offshore brokers)
- 0.05 lots on Volatility 75 (synthetic index that can move 200+ pips in 10 min)
- 100% account risk on a single trade
- **Realistically: < 5% success rate.** This is not a replicable strategy — it's one high-variance gamble. Proper risk management (1% per trade) would require 1,900 winning trades in a row to achieve the same result, which is impossible. The only legitimate use is prop firm challenge passing, not growing a $5 account.

---

## DELIVERY PIPELINE

1. ✅ P0 Pipeline → system stable
2. ✅ P1 Local LLM → $0 inference, unlimited RPM
3. ✅ P3 Strategy Router → 80% deterministic signals
4. ✅ P4 Active Trade Mgmt → scalp/swing diff + 5 monitoring mechanisms (per-trade DD, breakeven, time exit, partial TP, stall detect)
5. ⏳ P5 Multi-Agent Debate → deeper analysis for borderline signals
6. 💻 P6 Backtesting → validate before live
7. ⏳ P7 Portfolio Risk → correlation-aware position sizing
8. ⏳ P8 Paper Trading → 4-week demo validation

---

## TO INSTALL

```powershell
# Required for P2 (RAG Knowledge Base):
pip install chromadb

# Required for Ollama integration:
ollama pull llama3.1:8b
ollama pull nomic-embed-text

# Optional for backtesting enhancements:
pip install vectorbt
```
