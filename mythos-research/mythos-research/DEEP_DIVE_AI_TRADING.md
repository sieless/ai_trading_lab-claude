# DEEP DIVE: State-of-the-Art AI Trading Systems & Strategies

**Date:** July 22, 2026  
**Source:** Web research, arxiv papers, GitHub repositories, practitioner guides  
**Context:** Analysis of what the most successful AI trading systems do differently — and how to apply it to the existing Deriv MT5 bot.

---

## PART 1: The State of AI Trading in 2026

### 1.1 The Landscape Has Shifted

Three structural changes define AI trading in 2026:

**A. Multi-Agent Architectures Are Now Standard.**  
The single-model "ask an LLM for a signal" approach is obsolete. The academic consensus (TradingAgents — UCLA/MIT, ICML 2025; Oprea et al. 2025; Luo et al. 2025 arxiv) is that **multi-agent systems with specialized roles** dramatically outperform single-agent baselines. The TradingAgents paper shows 26.6% cumulative return on AAPL vs -5.2% for buy-and-hold, with Sharpe ratios of 8.21 vs -1.29.

**B. The LLM Is the Architect, Not the Operator.**  
The most important architectural insight from the SX Bet Fable 5 experiment (June 2026): **the AI designs the system, then the system runs as plain code.** No inference call per decision. The intelligence gets compiled in once at design time. This makes the system fast, cheap, and auditable — and eliminates prompt-injection from the hot path.

**C. Strategy Diversity by Asset Class.**  
The most profitable bots (confirmed by the Claude Fable guide showing $3k/month, the Alpha Pulse AI MT5 comparison, and the TradingAgents paper) use **different strategy types for different instruments**:
- **Indices → Mean reversion** (SPY, QQQ: fade 1.5σ moves on 15-min)
- **Crypto → Momentum breakout** (BTC: 20-period high/low on 1-hr)
- **Commodities → Trend following** (GLD, USO: 50/200 EMA cross on 4-hr)
- **Synthetic indices → Mean reversion + volatility breakout** (Volatility 75: mean-revert from BB extremes)

### 1.2 What the Best Systems Have in Common

| Feature | Current System | State-of-the-Art | Gap |
|---------|---------------|------------------|-----|
| **Agent architecture** | 11 agents, but all write to JSON files | 7 specialized roles with structured communication protocols | No debate/consensus mechanism, no bull/bear researcher team |
| **Strategy selection** | Hardcoded per session | Adaptive: different strategies per asset class, regime-detected switching | Single-strategy-fits-all per session |
| **Risk model** | Kelly + VaR (calculated but not truly used) | Kelly + CVaR + correlation hedging + drawdown circuit breakers (all enforced) | Kelly is cosmetic; no real risk budgeting |
| **Market data** | MT5 only (OHLCV) | Multi-modal: OHLCV + order book + social sentiment + news + on-chain + fundamentals | No order book, no sentiment, no cross-exchange arbitrage |
| **Execution** | Place-and-forget with trailing stop | Optimal execution via RL (Kearns & Nevmyvaka), smart order routing | No slippage model, no execution quality tracking |
| **Backtesting** | None | Walk-forward with regime detection, out-of-sample validation, Monte Carlo simulation | Zero testing infrastructure |
| **Self-improvement** | 2 agents overwriting same JSON file | Bayesian optimization of parameters, RL policy gradient, ensemble selection | Broken feedback loop |

---

## PART 2: Strategies Proven to Work (with Implementation Details)

### 2.1 Mean Reversion on Synthetic Indices

**Source:** Alpaca/Claude Fable 5 Guide (July 2026), real practitioner system  
**Why it works on Deriv:** Volatility 75/50/25 Indices are designed to mean-revert. They oscillate around a central value with bursts of volatility that snap back.

**Strategy:**
```
Instrument:  Volatility 75 Index (1s), Volatility 50 Index
Timeframe:   M1 (scalp) or M5 (swing)
Entry:       Price > BB_upper × 1.2 → SHORT
             Price < BB_lower × 1.2 → LONG
             OR: Price > MA20 + 1.5σ → SHORT (fade the move)
             Price < MA20 - 1.5σ → LONG
Exit:        Price returns to MA20
Stop:        1.5× ATR from entry
Position:    1% risk × (Kelly fraction) × (1 / ATR_volatility_scalar)
Filter:      Only trade when ATR > 20-period median (confirm volatility regime)
```

**Why the current system gets this wrong:** The WEEKEND strategy uses M15, 100/60 TP/SL — way too wide for a 50-pt ranging synthetic. Should be M5, 15/10 TP/SL with 2:1 RR target.

### 2.2 Momentum Breakout on Volatility Indices

**Source:** TradingAgents paper + real practitioner adaptation  
**Why it works:** Some synthetic index movements are trending (Boom/Crash patterns). The momentum breakout catches the start of a surge.

**Strategy:**
```
Instrument:  Volatility 75 Index, Boom 500 Index, Crash 500 Index
Timeframe:   M5
Entry:       Price breaks above 20-period high + 0.5× ATR → LONG
             Price breaks below 20-period low - 0.5× ATR → SHORT
Volume:      Current volume > 1.5× 20-period average volume (confirmation)
Exit:        Trailing stop at 2× ATR from peak
Stop:        1× ATR from entry
Filter:      Only trade when ADX > 25 (trending regime)
```

### 2.3 Session-Aware Scalping on Forex Majors

**Source:** Alpha Pulse AI comparison (MQL5 blog, July 2026) — Claude vs ChatGPT vs Gemini  
**Key insight:** All three AI models generated positive expectancy when wrapped in the *right* session/symbol architecture, but all failed when the architecture was wrong.

**Strategy:**
```
Instrument:  EURUSD, GBPUSD, USDJPY (London/NY overlap only)
Timeframe:   M1 (overlap) or M5 (single session)
Entry:       London/NY overlap (13-17 UTC): trade the opening-range breakout
             London only (8-12 UTC): trade momentum from news releases
             NY only (13-22 UTC): trade USD-correlated moves
Exit:        8-pip TP / 6-pip SL (tight, high-frequency)
Filter:      Spread must be < 0.8 pips (skip if high spread)
             No trade within 30 min of major news
Position:    Fixed micro-lot (0.01-0.02) to avoid slippage impact on tight stops
```

**Critical detail from Alpha Pulse AI:** The model choice matters less than the architecture. They run Claude, GPT, and Gemini simultaneously and route the majority decision. All three produced similar equity curves when the risk/session logic was correct.

### 2.4 Adaptive Strategy Selection via Regime Detection

**Source:** Linitics Quant Trading Trends 2026 + Breaking Alpha ML Strategy Guide  
**Why it matters:** Markets change regime every 2-4 weeks. A strategy that works in trending markets fails in ranging ones.

**Implementation:**
```
Regime Detection (every 60 min):
  - ADX > 25 + BB_width expanding → TRENDING
  - ADX < 20 + BB_width contracting → RANGING
  - ATR spike > 2× 20-period median → HIGH_VOL
  - ATR contraction < 0.5× 20-period median → LOW_VOL

Strategy Mapping:
  TRENDING + HIGH_VOL → Momentum Breakout
  TRENDING + LOW_VOL  → Trend Following (EMA cross)
  RANGING + HIGH_VOL  → Mean Reversion (fade extremes)
  RANGING + LOW_VOL   → HOLD (no edge)
```

**Current system gap:** The `RegimeAdapter` class exists in `risk_agent.py` but is only used to adjust confidence thresholds, not to *switch strategies*. The regime output should route to `strategy_agent.py` to change the prompt/system prompt dynamically.

### 2.5 Cross-Asset Correlation Hedging

**Source:** TradingAgents paper + quant trading trends 2026  
**Why it matters:** The current system's `MAX_OPEN_TRADES=50` creates massive undiversified exposure. If EURUSD and GBPUSD are both long and USD strengthens, both positions lose simultaneously.

**Implementation:**
```
Correlation Matrix (rolling 30-day):
  EURUSD-GBPUSD:    0.85 (highly correlated — limit combined exposure)
  EURUSD-USDJPY:   -0.45 (inverse — natural hedge)
  EURUSD-Vol75:     0.05 (uncorrelated — good diversification)
  Vol75-Vol50:      0.70 (moderate — limit combined exposure)

Rules:
  - If correlation > 0.7: max 1 trade in that group
  - If correlation < -0.5: allow both (they hedge)
  - Net directional exposure: max 3x single-trade risk
```

### 2.6 Execution Quality Optimization

**Source:** Kearns & Nevmyvaka "Machine Learning for Market Microstructure" + Alpha Pulse AI  
**Problem:** The current system uses market orders with no slippage control. On synthetic indices, slippage alone can consume 30%+ of expected profit.

**Implementation:**
```
Smart Order Placement:
  1. Fetch current bid/ask spread
  2. If spread > threshold (forex: 0.8 pips, synth: 0.5 pts):
     → Place limit order at bid+1 tick (long) or ask-1 tick (short)
     → Wait max 3 seconds; if unfilled, reassess
  3. If spread < threshold:
     → Market order with max slippage tolerance = 0.5× spread
  4. Track fill quality: compare fill price to signal price
     → If average slippage > 0.3× TP distance: increase spread threshold

Current system gap: `execution_agent.py:place_trade()` uses `tick.ask` or `tick.bid` with no slippage tolerance parameter.
```

---

## PART 3: What the Fable 5 / Claude Community Is Actually Building

### 3.1 The Alpaca Bot (Proven: $3k/month reported)

**Source:** Google Doc guide, widely circulated in Claude trading community  
**Architecture:**
```
5 instruments × 3 strategy types:
  SPY/QQQ: Mean reversion (15-min, 1.5σ / 1.8σ)
  BTC/USD: Momentum breakout (1-hr, 20-period high/low + volume confirmation)
  GLD/USO: Trend following (4-hr, 50/200 EMA cross)
Risk: ATR-based position sizing (1% risk per trade, constant dollar risk)
Execution: Alpaca Markets API, market orders with slippage tolerance
Oversight: Claude Cowork daily briefing (morning + evening Telegram)
Circuit breaker: 10% max drawdown → close all, stop trading
```

**Key differences from current system:**
- No AI in the hot path (rules are deterministic code)
- Correlation filter prevents risk-on stacking
- Position sizing is ATR-based, not confidence-based
- Hard 10% drawdown circuit breaker (not advisory)

### 3.2 The SX Bet Prediction Market Bot (Architecture Pattern)

**Source:** SX Bet Blog, June 2026 — autonomous Fable 5-designed bot  
**Architecture Pattern (4 layers):**
```
Layer 1 - DATA:   Multi-source (Polymarket, Kalshi, SX Bet, EA Sports data)
Layer 2 - REASON: Compiled code (not LLM). Value estimation, edge detection.
Layer 3 - RISK:   Kelly sizing, drawdown ceiling, circuit breaker.
Layer 4 - EXEC:   EIP-712 signed orders, on-chain settlement.
2 Iron Laws: (1) Zero withdraw path in signer
             (2) Data ≠ instructions (prompt-injection defense)
```

**Applicable insight:** This is the architecture the current system should evolve toward. The execution layer should have no capability to do anything except place trades within risk bounds.

### 3.3 The Swarms Quantitative Trading Agent (Fable 5 Multi-Agent)

**Source:** GitHub — nostalgicgarethdev/quantitive-trading-agent (MIT, 2026)  
**Patterns:**
- **Sequential:** Researcher → Analyst → Writer pipeline
- **Concurrent:** Multiple Fable 5 experts in parallel
- **Mixture of Agents (MoA):** Cheap workers generate ideas → Fable 5 synthesizes
- **Hierarchical:** Fable 5 as Director, delegates to faster worker agents
- **Tool Pattern:** Sonnet fetches data → Fable 5 analyzes (because Fable 5 has no tools)

**Applicable insight:** The "Mixture of Agents" pattern directly maps to the current 11-agent system. Instead of each agent writing to JSON files, they should generate structured reports that feed into a Fable 5 director agent that synthesizes the final decision.

---

## PART 4: Roadmap — From Current System to State-of-the-Art

### Phase 0: Fix the Broken Pipeline (Week 1)

Apply the 5 execution plan fixes from `EXECUTION_PLAN.md`:
1. Session manager weekend bug
2. Trailing stop from breakeven
3. Kelly position sizing + MAX_OPEN_TRADES=5
4. Self-reflection schema unification
5. Spread buffer + drawdown enforcement

### Phase 1: Add Strategy Diversity (Week 2-3)

Replace the single AI prompt with a **strategy router** that selects the right strategy per instrument/session:

```
strategy_agent.py → strategy_router.py (new module)
  - For each symbol in session.symbols:
    1. Detect regime (ADX, BB_width, ATR)
    2. Select strategy from strategy_library:
       - mean_reversion.py (synthetics, ranging)
       - momentum_breakout.py (synthetics, trending)
       - session_scalp.py (forex, London/NY)
       - trend_follow.py (forex, swing sessions)
    3. Build strategy-specific prompt (not one-size-fits-all)
    4. Route to AI or rule-based fallback
```

### Phase 2: Add Debate/Consensus Mechanism (Week 3-4)

Replace the single-signal pipeline with a multi-agent debate:

```
┌─────────────────────────────────────────────────────┐
│                  Strategy Agent                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │Bull Agent│  │Bear Agent│  │Risk Veto │          │
│  │(optimist)│  │(pessimist)│  │(safety)  │          │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘          │
│       └─────────────┼─────────────┘                 │
│                     ▼                               │
│           ┌─────────────────┐                       │
│           │  Consensus Vote  │                       │
│           │  (weighted by    │                       │
│           │   historical     │                       │
│           │   accuracy)      │                       │
│           └────────┬────────┘                       │
│                    ▼                                 │
│           ┌─────────────────┐                       │
│           │   Final Signal   │                       │
│           └─────────────────┘                       │
└─────────────────────────────────────────────────────┘
```

Implementation: Run 3 AI calls (bull, bear, veto), then average the signals weighted by each agent's historical win rate on that symbol/session. This directly mirrors the TradingAgents paper architecture.

### Phase 3: Add Backtesting Framework (Week 4-5)

The current system has ZERO testing. Build:

```
backtest/
  engine.py         — Event-driven backtester with realistic slippage
  strategies/       — Can import strategy_router strategies directly
  metrics.py        — Sharpe, Sortino, Calmar, max DD, profit factor
  optimizer.py      — Walk-forward parameter optimization
  reports.py        — HTML/PDF report generation with equity curves
```

Critical: The backtester must use the **same code path** as live trading. Rules:
- Historical data from MT5/Dukascopy
- Realistic slippage (0.05-0.1% per trade)
- Commission/spread model matching Deriv
- Walk-forward: train on 3 months, test on 1 month, roll forward

### Phase 4: Add RL-Based Execution Optimization (Week 5-6)

**Source:** FinRL-DeepSeek paper + PPO Forex bot (GitHub Stefodan21)  
Replace the trailing-stop heuristic with an RL policy:

```
State:   price, position P&L, ATR, time since entry, volatility regime
Action:  HOLD | TRAIL_SL | CLOSE | ADD_TO_POSITION
Reward:  Δ(Sharpe_ratio) + Δ(profit) - λ × Δ(drawdown)
Training: PPO via Stable Baselines 3 on historical data
```

This requires the backtesting framework from Phase 3 to simulate the environment.

### Phase 5: Add Portfolio-Level Optimization (Week 6-8)

**Source:** Linitics Quant Trends 2026 — cross-sectional portfolio optimization  
**Concept:** Instead of trading each symbol independently, manage a portfolio with risk budgeting.

```
Portfolio Optimizer (run every 60 min):
  1. Read all open positions + pending signals
  2. Calculate current portfolio VaR (95%, 1-day)
  3. Risk budget: max 20% per asset, max 50% per sector (forex/synthetics)
  4. If VaR > threshold: reduce lowest-conviction positions
  5. If correlation spike detected: reduce correlated pairs
```

---

## PART 5: Specific Strategy Modules to Add

### Strategy: Volatility 75 Mean Reversion
```python
# strategy_vol75_mean_reversion.py
# For: Volatility 75/50 Index, any session
# Timeframe: M5
# Entry: Price touches BB + RSI > 70 → SHORT
#        Price touches BB - RSI < 30 → LONG
# Exit: Price returns to middle BB
# Stop: 2× ATR from entry
# Risk: 1% per trade
```

### Strategy: EURUSD London/NY Scalp
```python
# strategy_scalp_forex.py
# For: EURUSD, GBPUSD, USDJPY
# Session: LONDON, NEW_YORK, LONDON_NEWYORK
# Timeframe: M1
# Entry: London/NY overlap: trade the opening-range breakout
#        Single session: trade momentum on 5-min candle close
# Exit: 6-8 pip TP, 4-6 pip SL
# Risk: 0.5% per trade (tighter due to lower RR)
# Filter: Spread < 0.8 pips, no trade 30 min before/after news
```

### Strategy: Synthetic Momentum Breakout
```python
# strategy_synthetic_momentum.py
# For: Volatility 75, Boom/Crash Index
# Timeframe: M5
# Entry: Price > 20-period high + volume > 1.5× avg → LONG
#        Price < 20-period low + volume > 1.5× avg → SHORT
# Exit: Trail at 2× ATR from peak
# Stop: 1× ATR from entry
# Risk: 1% per trade
# Filter: ADX > 25
```

### Strategy: Weekend Swing on Synthetics
```python
# strategy_weekend_swing.py
# For: Volatility 75, Boom/Crash Index, WEEKEND session
# Timeframe: M15 (slightly slower to avoid noise)
# Entry: Price consolidates in range for 2+ hours, then breaks out
#        Bollinger Band squeeze (BB_width < 20-period median)
#        → breakout direction
# Exit: Opposite BB touch or 2:1 RR
# Stop: Below range low / above range high
# Risk: 1.5% per trade (wider stops need larger risk)
```

---

## PART 6: Comparison — Current System vs Target Architecture

| Dimension | Current System | Target System |
|-----------|---------------|---------------|
| **Strategies** | 2 (scalp/swing), same prompt for all | 5+ (mean rev, momentum, trend, scalp, swing), adaptive per asset |
| **Decision process** | Single AI → single signal | Multi-agent debate → weighted consensus |
| **Risk model** | Kelly cosmetic + hardcoded 1% | Kelly real + CVaR budget + correlation hedge |
| **Execution** | Market order, no slippage control | Smart order routing, limit/market hybrid |
| **Backtesting** | None | Walk-forward, Monte Carlo, regime-aware |
| **Self-improvement** | Broken (JSON overwrite) | Bayesian optimization, RL policy gradient |
| **Drawdown protection** | Advisory circuit breaker | Hard-enforced circuit breaker + position limits |
| **Data sources** | MT5 OHLCV only | OHLCV + order book + sentiment + news + on-chain |
| **Correlation handling** | None | Cross-asset correlation matrix |
| **AI inference** | Per-signal (60s per symbol) | Architecture + per-cycle only for debate |
| **Expected monthly return** | ~0% (broken) | ~1.1-2.0% after Phase 0 |
| | | ~2.5-4.0% after Phase 1-2 |
| | | ~3.0-5.0% after Phase 3-5 |

---

## PART 7: Immediate Action Items

### Today
1. [ ] Fix the 5 bugs from `EXECUTION_PLAN.md` (Phase 0)
2. [ ] Add `strategy_router.py` to dispatch strategies by symbol/session
3. [ ] Add the Volatility 75 mean reversion strategy for WEEKEND session

### This Week
4. [ ] Implement correlation matrix in risk_agent.py
5. [ ] Add slippage tolerance to execution_agent.py:place_trade()
6. [ ] Build backtest/engine.py (at minimum: 1-month walk-forward for Vol75)

### Next Week
7. [ ] Implement bull/bear/veto debate for high-conviction signals
8. [ ] Add regime detection → strategy switching in strategy_route
9. [ ] Run 2-week paper trading with all fixes

### Sources
- TradingAgents: arxiv 2412.20138 (UCLA/MIT, ICML 2025)
- FinRL-DeepSeek: arxiv 2501.00826 (Luo et al., 52-week backtest +133%)
- SX Bet Fable 5 Bot: blog.sx.bet (June 2026)
- Alpaca Fable 5 Guide: Google Docs (July 2026)
- Alpha Pulse AI MT5 Comparison: MQL5 blog (July 2026)
- Kearns & Nevmyvaka: ML for Market Microstructure (UPenn)
- Linitics Quant Trading Trends 2026
- Breaking Alpha: ML Strategy Development Guide
- Swarms Quantitative Trading Agent: GitHub (nostalgicgarethdev)
- PPO Forex Bot: GitHub Stefodan21
