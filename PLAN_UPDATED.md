# **AI TRADING LAB - UPDATED PHASED PLAN**
# **Including PCB Strategy Integration**

---

## **PHASE 1-4: COMPLETED** ✅

| Phase | Status | Key Changes |
|-------|--------|-------------|
| Phase 1 | ✅ Complete | Deriv token, requirements, encoding, timestamps, idempotency cleanup |
| Phase 2 | ✅ Complete | Independent strategy loops, lot sizing, ATR, risk bypass removed |
| Phase 3 | ✅ Complete | Strategy-specific trailing stops, dynamic TP, trail config pipeline |
| Phase 4 | ✅ Complete | BOS/ChoCh detection, CRT detection, integrated into all strategies |

---

## **NEW STRATEGY: PCB (PRECIOUS CANDLE BREAKTHROUGH)**

### **What is PCB?**

**Precious Candle Breakthrough (PCB)** is a candlestick breakout strategy that identifies a significant "precious candle" and trades breakouts above/below its range.

### **Core Concept**

```
Precious Candle = A significant candle (large body, high volume, or at key level)
Breakout = Price breaks above high (BUY) or below low (SELL)
```

### **How PCB Works**

#### **Step 1: Identify the Precious Candle**
The precious candle is identified by:
- **Large body**: Body > 70% of total range (expansion candle)
- **High volume**: Volume > 1.5x average volume
- **Key level**: At support/resistance, round number, or VWAP
- **Session candle**: First candle of London/NY session

#### **Step 2: Set Breakthrough Levels**
```
Precious Candle:
  High = 4285  → BUY breakout level
  Low  = 4255  → SELL breakout level
```

#### **Step 3: Wait for Breakout**
```
BUY:  Price closes ABOVE 4285 → Enter long
SELL: Price closes BELOW 4255 → Enter short
```

### **PCB Example**

```
XAUUSD 5-Minute Chart:

Time    Open    High    Low     Close   Volume
08:00   4270    4285    4265    4280    1500  ← Precious Candle (large body)
08:05   4280    4282    4275    4278    800
08:10   4278    4290    4276    4288    1200  ← BREAKOUT! Close > 4285
                                ↑
                         BUY Signal @ 4288

Entry:     4288
Stop Loss: 4265 (below precious candle low)
Take Profit: 4335 (1:2 risk-reward)
```

### **PCB vs Other Strategies**

| Feature | PCB | ORB | CRT | Mean Reversion |
|---------|-----|-----|-----|----------------|
| Reference | Single candle | 30-min range | Range→Expansion | BB/RSI extremes |
| Signal | Breakout of candle range | Breakout of ORB range | Expansion after accumulation | Reversal at extremes |
| Best For | Trend continuation | Session opens | Accumulation breakouts | Range-bound markets |
| Timeframe | Any (M5 preferred) | M5 (London/NY) | Any | Any |
| Win Rate | ~55-60% | ~50-55% | ~60-65% | ~65-70% |

### **Why PCB is Useful**

1. **Simple Logic**: Easy to understand and implement
2. **Works in Trends**: Captures momentum breakouts
3. **Clear Levels**: Precise entry/exit points
4. **Complementary**: Works alongside ORB and CRT
5. **Multi-timeframe**: Can be used on any timeframe

### **PCB Integration Plan**

#### **New File: `strategies/pcb_strategy.py`**

```python
class PCBStrategy:
    """
    Precious Candle Breakthrough Strategy
    
    Identifies significant candles and trades breakouts
    above/below their range.
    """
    
    def __init__(self):
        self.name = "pcb_breakout"
        self.min_body_ratio = 0.7  # Body must be > 70% of range
        self.min_volume_mult = 1.5  # Volume must be > 1.5x average
        self.lookback_candles = 20  # Candles to look back for precious candle
        
    def generate(self, summary: dict) -> Optional[dict]:
        # 1. Find precious candle
        # 2. Check for breakout
        # 3. Confirm with BOS/CRT
        # 4. Generate signal with lot sizing
        pass
```

#### **Integration Points:**

1. **strategy_agent.py**: Add PCB loop (runs every 60 seconds)
2. **strategy_router.py**: Add PCBStrategy to strategy list
3. **structures.py**: Add PCB-specific structure detection
4. **execution_agent.py**: Add PCB trailing config

#### **PCB Trailing Config:**

```python
STRATEGY_TRAIL_CONFIG = {
    # ... existing configs ...
    "pcb_breakout": {
        "trail_trigger_pips": 10,
        "trail_distance_pips": 5,
        "partial_close_rr": 1.5,
        "partial_close_pct": 0.4,
        "breakeven_rr": 1.0,
        "breakeven_buffer_pips": 1,
    },
}
```

### **PCB Expected Performance**

| Metric | Expected | Notes |
|--------|----------|-------|
| Win Rate | 55-60% | Higher in trending markets |
| Average R:R | 1.5:1 | With trailing stops |
| Trades/Day | 2-5 | Depending on volatility |
| Best Sessions | London, NY | High volume periods |
| Best Pairs | XAUUSD, GBPJPY | Volatile instruments |

---

## **PHASE 5: INTEGRATION & TESTING**

### **Step 5.1 — Integrate ORB Monitor into Orchestrator**

**Current State:** `orb_monitor.py` runs as separate script, not in orchestrator.

**Action:** Add as agent #14 in `orchestrator.py`.

**File:** `orchestrator.py` lines 440-454

**Change:**
```python
agents = [
    # ... existing 13 agents ...
    ("ORBMonitor", "orb_monitor.py", "bright_blue"),  # Agent #14
]
```

### **Step 5.2 — Add PCB Strategy**

**New File:** `strategies/pcb_strategy.py`

**Features:**
- Identifies precious candles (large body + high volume)
- Monitors for breakouts above/below
- Integrates BOS/CRT confirmation
- Uses lot sizing and trailing stops

### **Step 5.3 — Update Strategy Router**

**File:** `strategies/strategy_router.py`

**Change:**
```python
from .pcb_strategy import PCBStrategy

self.strategies = [
    ORBStrategy(),
    PCBStrategy(),      # NEW
    MeanReversionStrategy(),
    MomentumBreakoutStrategy(),
]
```

### **Step 5.4 — Add PCB Loop to Strategy Agent**

**File:** `strategy_agent.py`

**Add:**
```python
def run_pcb_loop():
    """PCB loop for all symbols. Runs every 60 seconds."""
    pcb = PCBStrategy()
    while True:
        # ... PCB logic ...
        time.sleep(60)
```

### **Step 5.5 — Add PCB Trailing Config**

**File:** `execution_agent.py`

**Add to STRATEGY_TRAIL_CONFIG:**
```python
"pcb_breakout": {
    "trail_trigger_pips": 10,
    "trail_distance_pips": 5,
    "partial_close_rr": 1.5,
    "partial_close_pct": 0.4,
    "breakeven_rr": 1.0,
    "breakeven_buffer_pips": 1,
},
```

### **Step 5.6 — Add Circuit Breaker to Orchestrator**

**File:** `orchestrator.py` lines 480-494

**Add:**
```python
restart_counts = {}

while True:
    for name, script, color in agents:
        proc = processes.get(name)
        if proc and proc.poll() is not None:
            count = restart_counts.get(name, 0)
            if count >= 5:
                logger.error(f"Agent {name} exceeded max restarts. Pausing.")
                continue
            
            backoff = min(60, 15 * (2 ** count))
            time.sleep(backoff)
            
            new_proc = run_agent(name, script)
            processes[name] = new_proc
            restart_counts[name] = count + 1
```

### **Step 5.7 — Add Log Rotation**

**File:** `logging_setup.py`

**Add:**
```python
from logging.handlers import RotatingFileHandler

handler = RotatingFileHandler(
    f"logs/{agent_name}.log",
    maxBytes=5*1024*1024,  # 5MB
    backupCount=3
)
```

### **Step 5.8 — Verify All Changes**

**Test Sequence:**
1. `python test_deriv_token.py` — Verify Deriv connection
2. `python main.py` — Start all 15 agents
3. Monitor for PCB signals
4. Verify trailing stops work
5. Check log rotation

---

## **COMPLETE STRATEGY LIST (Post-Phase 5)**

| # | Strategy | File | Purpose | Loop |
|---|----------|------|---------|------|
| 1 | ORB Breakout | `orb_strategy.py` | XAUUSD session opens | 5 min |
| 2 | PCB Breakout | `pcb_strategy.py` | **NEW** Candle breakouts | 1 min |
| 3 | Mean Reversion | `mean_reversion.py` | RSI/BB reversals | 1 min |
| 4 | Momentum Breakout | `momentum_breakout.py` | MACD breakouts | 1 min |

---

## **FILES MODIFIED SUMMARY (Phase 5)**

| File | Action | Purpose |
|------|--------|---------|
| `orchestrator.py` | Add agent #14, circuit breaker | ORB monitor integration |
| `strategies/pcb_strategy.py` | **NEW** | PCB strategy |
| `strategies/strategy_router.py` | Add PCBStrategy | Router integration |
| `strategy_agent.py` | Add PCB loop | Independent PCB thread |
| `execution_agent.py` | Add PCB trailing config | PCB trade management |
| `logging_setup.py` | Add log rotation | Log management |

---

## **EXPECTED OUTCOMES**

### **After Phase 5:**

| Metric | Before | After |
|--------|--------|-------|
| Strategies | 3 | 4 (with PCB) |
| Agents | 13 | 14 (with ORB Monitor) |
| PCB Coverage | None | Full integration |
| Log Rotation | None | 5MB max, 3 backups |
| Circuit Breaker | None | Max 5 restarts |

### **PCB Expected Contributions:**

| Metric | Expected |
|--------|----------|
| Additional Trades | 1-3 per day |
| Win Rate | 55-60% |
| Average R:R | 1.5:1 |
| Correlation with ORB | Low (different triggers) |
| Portfolio Diversification | Moderate |

---

## **NEXT STEPS**

1. **Implement Phase 5** (current session)
2. **Create PCB strategy** (new file)
3. **Test full pipeline**
4. **Monitor performance**
5. **Phase 6: Cleanup & Documentation**

---

**Plan Updated: 2026-09-16**
**PCB Integration: Ready for Implementation**
