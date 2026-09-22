# Fable 5 Review — AI Trading Lab Implementation Plan

> **Reviewed by:** Claude Fable 5 (via NVIDIA NIM via FCC proxy)
> **Date:** 2026-07-22
> **Model:** nvidia/nemotron-3-super-120b-a12b (FCC proxy → Fable 5)

---

## Executive Summary

Fable 5 identified **critical gaps** in the original plan:

1. **Phase 0 is insufficient** — needs watchdogs, idempotent orders, circuit breakers
2. **SQLite WAL is correct** for this scale, but needs schema versioning + change notification
3. **5 strategies is too many** for $10 — start with 2-3
4. **0.5% risk/trade is too conservative** — $0.05 on $10 will rarely trigger stops
5. **Missing: Supervisor agent, order idempotency, lot size quantizer, LLM cost guard**
6. **CVaR 95% > VaR 95%** for micro-accounts (captures tail risk)
7. **Docker Compose > bare Python** even at this scale

---

## Revised Priority Order (Fable 5 P0-P5)

### P0 — CRITICAL (Days 1-5)
| # | Action | Reason |
|---|--------|--------|
| 0.1 | **Add Supervisor/Watchdog + heartbeat table** | Prevents stuck/lost trades |
| 0.2 | **Migrate secrets to .env + vault** | Removes credential leakage |
| 0.3 | **Create minimal SQLite schema** (agents, heartbeat, orders, state) | Reliable IPC |
| 0.4 | **Fix ExecutionAgent main loop** (while-True, 0.5s poll, try/except, heartbeat) | Baseline for trading |
| 0.5 | **Add order idempotency + lot quantizer** | Prevents duplicate/oversized orders |
| 0.6 | **Add timeout/circuit-breaker on LLM calls** | Prevents agent hangs |

### P1 — HIGH (Days 6-12)
| # | Action | Reason |
|---|--------|--------|
| 1.1 | **Write pytest suite** (IPC + ExecutionAgent, mocked MT5/LLM) | Regression safety |
| 1.2 | **Structured logging** (JSON lines, correlation ID) | Debugging |
| 1.3 | **Health-check HTTP endpoint per agent** (`/health`) | Monitoring |
| 1.4 | **Deploy via Docker Compose** | Reproducibility |

### P2 — MEDIUM (Days 13-21)
| # | Action | Reason |
|---|--------|--------|
| 2.1 | **2 core strategies** (mean-reversion + momentum-breakout) | Confidence before expansion |
| 2.2 | **Fixed-risk sizing** (1% equity) + max 3 concurrent + correlation filter | Risk alignment |
| 2.3 | **Supervisor/Dashboard** (FastAPI /metrics + simple HTML) | Visibility |

### P3 — MEDIUM (Days 22-35)
| # | Action | Reason |
|---|--------|--------|
| 3.1 | **LangGraph debate graph** (4 analysts → ResearchManager → Trader → Risk Veto → PM) | Robust reasoning |
| 3.2 | **Prompt cache + Ollama fallback** | Cost control |
| 3.3 | **Walk-forward backtest** (3mo train/1mo test) + Monte Carlo (5000 sims) | Validation |

### P4 — MEDIUM (Days 36-50)
| # | Action | Reason |
|---|--------|--------|
| 4.1 | **Portfolio Optimizer** (CVaR 95% limit) | Tail risk protection |
| 4.2 | **Drawdown circuit breaker** (8% halt, 4% reduce after 2 consecutive losses) | Streak risk |
| 4.3 | **RL trailing stop (PPO)** via Stable Baselines 3 | Adaptive exits |

### P5 — LOW (Days 51-70)
| # | Action | Reason |
|---|--------|--------|
| 5.1 | **Live paper trade** ($10, 4 weeks) | Final validation |
| 5.2 | **Graduation criteria**: Sharpe>1.5, MaxDD<5%, RoR<1% per week | Go/No-Go |

---

## Key Corrections from Fable 5

### Risk Per Trade
- **Original:** 0.5% ($0.05 on $10) — too conservative, rarely triggers stops
- **Revised:** 1% ($0.10 on $10) OR fixed 0.01 lot with ATR-based stops
- **Rationale:** 0.01 lot on Deriv = $0.01/point. Need ~10 point move to risk $0.10. 5-point move for $0.05. With ATR~3-5 on M5, 1% is achievable.

### Strategy Count
- **Original:** 5 strategies from Day 11
- **Revised:** 2 strategies (mean-reversion + momentum-breakout), add more only after paper validation
- **Rationale:** 3 max trades split across 5 strategies = idle strategies + noise in meta-eval

### IPC Choice
- **SQLite WAL confirmed correct** for low-frequency (5min bars, 1Hz agent updates)
- **Add:** Schema versioning (Alembic-style), change-notification (WAL-hook or lightweight Redis pub/sub), hourly backup
- **Migration path:** JSON → SQLite → Redis Streams (if high-frequency later)

### Backtesting Stack
- **Original:** backtesting.py v0.6.5 exclusively
- **Revised:** backtesting.py for unit tests, **vectorbt** for walk-forward + Monte Carlo + ML labeling
- **Rationale:** vectorbt is Numba-accelerated, 100x faster for parameter sweeps

### Telegram Commands
- **Original:** 25 commands
- **Revised:** 6 core commands: `/status`, `/pause`, `/resume`, `/closeall`, `/risk`, `/llmusage`, `/version`
- **Optional:** `/strat <name> <enable|disable>` for per-strategy toggling

### Deployment
- **Original:** Bare Python
- **Revised:** Docker Compose (one service per agent type, named volume for SQLite, restart policies)
- **Why:** Reproducible, secret injection, resource limits, easy Redis/Monitoring addition later

---

## New Components Added by Fable 5

1. **SupervisorAgent** — watches heartbeat table, restarts crashed agents, sends Telegram alerts
2. **LLM Cost Guard** — usage counter per minute, auto-switch to Ollama if approaching FCC limit
3. **Order Idempotency** — client-order-id (UUID) derived from strategy+timestamp+nonce, `sent_orders` table
4. **Lot Size Quantizer** — floor to nearest allowed lot step (0.01, 0.02...) after Kelly calculation
5. **Slippage Model** — `slippage_bps = base + k * (ATR/price)` + latency jitter (10-50ms normal)
6. **Audit Trail** — every signal → debate → order stored in `decisions` table
7. **Correlation Limits** — rolling 30-min returns, reject if cluster notional > 2% equity
8. **Secrets Rotation Script** — pulls from vault, rewrites container env, SIGHUP agents
9. **Prometheus Metrics** — FastAPI `/metrics` endpoint, Grafana or simple HTML dashboard
10. **Recovery Procedure** — on heartbeat loss: SIGTERM → graceful shutdown → reconcile with broker → FLAT if mismatch

---

## Revised Timeline

```
Week 1:  Phase 0 (P0)           → Supervisor, SQLite schema, ExecutionAgent fix, secrets
Week 2:  Phase 1 (P1)           → pytest, logging, health endpoints, Docker Compose
Week 3:  Phase 2a (P2)          → 2 strategies, router, fixed-risk sizing
Week 4:  Phase 2b (P2)          → Dashboard, correlation filter, risk alignment
Week 5:  Phase 3a (P3)          → LangGraph debate (4 analysts + manager)
Week 6:  Phase 3b (P3)          → Debate validation, walk-forward backtest
Week 7:  Phase 4 (P4)           → CVaR optimizer, drawdown breaker, PPO trailing
Week 8:  Phase 5 (P5)           → Live paper ($10, 4 weeks begins)
Week 9-12: Monitoring + tuning  → Daily review, graduation criteria check
```

---

## Fable 5 Final Quote

> "Resilience FIRST — Without watchdogs, idempotent orders, and a reliable IPC layer, any sophisticated strategy or LLM debate is a house of cards. Keep the interaction surface small. Leverage the existing stack. Plan for growth. Monitor relentlessly."
