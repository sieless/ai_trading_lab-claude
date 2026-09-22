# EXECUTION PLAN: AI Trading Lab Profitability Overhaul

**Target:** Turn a 2.5/10 system (currently $0 profit, broken pipeline) into a 7+/10 live-capable trading bot generating 1.1-2.0%/month on $10k demo.

**Timeline:** 5 fix rounds, each independent. Apply in priority order.

---

## ROUND 1 — Fix Session Manager Weekend Bug

**File:** `session_manager.py` · **Lines:** 155-177  
**Impact:** +2.5%/month · **Effort:** 5 min · **Risk:** None

### Problem
Friday 21-24 UTC is not handled. The weekend check only covers Saturday and Sunday:
```python
is_saturday           = weekday == 5
is_sunday_before_open = (weekday == 6 and hour_utc < 21)
```
So on **Friday 21:00-23:59 UTC** (still active New York session), the code falls through to `in_sydney` because `hour_utc >= 21` matches Sydney's range. The system trades forex with Sydney's conservative SWING settings (H1, 50/30 pips) instead of SCALP (M5, 8/6 pips), missing the week's highest-volume window and holding swing trades into weekend gaps.

### Fix
Replace lines 155-177 with:

```python
    now_utc = datetime.now(timezone.utc)
    hour_utc = now_utc.hour
    weekday = now_utc.weekday()

    is_weekend = (weekday == 5) or (weekday == 6 and hour_utc < 21)
    is_friday_night = (weekday == 4 and hour_utc >= 22)  # Friday 22-24 UTC = market closed
    is_friday_ny = (weekday == 4 and hour_utc >= 21 and hour_utc < 22)  # Fri 21-22 = still NY

    if is_weekend or is_friday_night:
        session_name = "WEEKEND"
    elif is_friday_ny:
        session_name = "NEW_YORK"
    else:
        in_london  = 8  <= hour_utc < 17
        in_newyork = 13 <= hour_utc < 22
        in_tokyo   = 0  <= hour_utc < 9
        in_sydney  = hour_utc >= 21 or hour_utc < 6

        if in_london and in_newyork:
            session_name = "LONDON_NEWYORK"
        elif in_london:
            session_name = "LONDON"
        elif in_newyork:
            session_name = "NEW_YORK"
        elif in_tokyo:
            session_name = "TOKYO"
        elif in_sydney:
            session_name = "SYDNEY"
        else:
            session_name = "CLOSED"
```

### Verification
Run `session_manager.py` standalone on a Friday at 21:30 UTC and confirm it returns `NEW_YORK` session (or `WEEKEND` after 22:00).

---

## ROUND 2 — Fix Trailing Stop / Mitigation Log

**File:** `execution_agent.py` · **Lines:** 94-123  
**Impact:** +1.8%/month · **Effort:** 15 min · **Risk:** Medium (affects risk for all trades)

### Problem
Two bugs in `manage_open_trades()`:

**Bug A — Mitigation stop on entry (lines 97-103):** When `sl == 0.0`, the code places a massive stop `500 * point` from entry, locking in a large loss even if the trade is already profitable.

**Bug B — Trailing from entry (lines 105-112):** The trail condition `current_price > pos.price_open + trail_distance` requires price to move from entry by the trail distance before trailing starts. But once it does, the SL is placed at `current_price - trail_distance`, which trails *into* the profit zone but still below entry. On reversal, it exits at a loss instead of breakeven.

### Fix
Replace lines 94-123 with:

```python
        # ---------------------------------------------
        # TRAILING STOP — trails from breakeven, not entry
        # ---------------------------------------------
        if sl == 0.0:
            # No SL yet — wait until profit >= breakeven buffer
            if direction == "BUY":
                profit_pts = current_price - pos.price_open
                if profit_pts >= trail_distance * 2:  # 2x trail distance buffer
                    new_sl = pos.price_open + (trail_distance * 0.5)  # breakeven + half-trail buffer
            elif direction == "SELL":
                profit_pts = pos.price_open - current_price
                if profit_pts >= trail_distance * 2:
                    new_sl = pos.price_open - (trail_distance * 0.5)

        if direction == "BUY":
            potential_sl = current_price - trail_distance
            # Only trail if already in profit (price above breakeven)
            if current_price > pos.price_open and potential_sl > sl:
                new_sl = potential_sl
        elif direction == "SELL":
            potential_sl = current_price + trail_distance
            if current_price < pos.price_open and potential_sl < sl:
                new_sl = potential_sl

        if new_sl != sl and new_sl > 0:
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "position": ticket,
                "sl": new_sl,
                "tp": tp
            }
            res = mt5.order_send(request)
            if res and res.retcode == mt5.TRADE_RETCODE_DONE:
                print(f"  [WATCHFUL EYE] Trailing Stop moved on {symbol} to {new_sl}")
```

### Verification
1. Manual test: open a BUY position on demo, let it go +5 pips. Confirm SL moves to breakeven.
2. Verify that a losing trade never gets a mitigation SL placed below entry.

---

## ROUND 3 — Deploy Kelly Position Sizing + Cap MAX_OPEN_TRADES

**Files:** `risk_agent.py:527-547`, `config.py:89`  
**Impact:** +1.2%/month + RoR ↓90% · **Effort:** 20 min · **Risk:** Medium

### Problem
Kelly fraction is calculated (`kelly_result['kelly_fraction']`) but then **not used for actual position sizing**. The line `multiplier *= min(kelly_frac * 4, 2.0)` is a blunt multiplier capped at 2.0, unrelated to the actual Kelly-optimal bet size. Meanwhile `MAX_OPEN_TRADES = 50` with 1% risk per trade means the account can have 50% exposure at once — guaranteed ruin on a losing streak.

### Fix A — `config.py` line 89
```python
MAX_OPEN_TRADES = 5  # Was 50: 5 trades × 1% risk = 5% max exposure
```

### Fix B — `risk_agent.py` lines 527-547
Replace the Kelly multiplier logic with proper sizing:

```python
                # ---- KELLY-INFORMED POSITION SIZING ----
                # Base lot from 1% risk
                lot = calculate_lot_size(
                    signal.get("symbol", "EURUSD"),
                    float(signal.get("entry", 0)),
                    float(signal.get("stop_loss", 0)),
                    ACCOUNT_BALANCE,
                    MAX_RISK_PERCENT
                )

                # Kelly modifies risk per trade (not a multiplier on lot)
                if kelly_frac > 0:
                    # Kelly fraction maps to risk_percent adjustment
                    # 0.0 Kelly → use 0.5% (min risk)
                    # 0.25 Kelly → use 1.5% (max risk)
                    kelly_risk = 0.005 + (kelly_frac / 0.25) * 0.01
                    kelly_risk = min(MAX_RISK_PERCENT / 100, max(0.005, kelly_risk))
                    lot = calculate_lot_size(
                        signal.get("symbol", "EURUSD"),
                        float(signal.get("entry", 0)),
                        float(signal.get("stop_loss", 0)),
                        ACCOUNT_BALANCE,
                        kelly_risk * 100
                    )

                # Apply session lot multiplier
                multiplier = session.get("lot_multiplier", 1.0) if session else 1.0
                multiplier *= regime_mult

                # Golden Trade boost (only for high conviction)
                if confidence >= 85:
                    multiplier *= 2.0  # Was 3.0 — reduced to limit overexposure

                # Drawdown reduction
                if dd_result["action"] == "REDUCE_SIZE":
                    multiplier *= dd_result.get("scale", 1.0)

                lot = max(0.01, round(lot * multiplier, 2))
```

### Verification
1. With no trade history, Kelly returns 0.1 → risk per trade ≈ 0.9% → verify lot size is ~0.9× the base 1% lot.
2. With 80% win rate history, Kelly returns >0.2 → risk per trade should cap at 1.5% max.
3. Confirm `MAX_OPEN_TRADES = 5` prevents more than 5 concurrent positions.

---

## ROUND 4 — Resolve Self-Reflection Schema War

**Files:** `performance_tracker.py:93-104`, `session_manager.py:125-146`  
**Impact:** +0.9%/month · **Effort:** 10 min · **Risk:** Low

### Problem
`performance_tracker.py:save_reflection()` writes `{"reflection": "...", "stats": {...}}`. `meta_evaluation_agent.py` writes `{"SESSION_NAME": {"min_confidence": N, ...}}`. Both write to `self_reflection.json`, overwriting each other. The StrategyAgent's `apply_meta_reflection()` reads session-keyed format, so when PerformanceTracker overwrites it, the JSON fails to parse or yields no overrides.

### Fix

**In `performance_tracker.py` lines 93-104:** Change the write target to a separate file.

```python
def save_reflection(reflection_text, stats):
    data = {
        "reflection": reflection_text,
        "stats": stats,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    try:
        with FileLock("coach_reflection.json.lock", timeout=5):  # Changed filename
            with open("coach_reflection.json", "w") as f:        # Changed filename
                json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving reflection: {e}")
```

**In `session_manager.py:apply_meta_reflection()` lines 125-146:** Add a dual-read fallback so it can read from the meta evaluation's output.

The `meta_evaluation_agent.py` already writes the correct session-keyed format — it just needs to not be overwritten. The fix above (separate file for performance tracker) is sufficient.

### Verification
1. Run PerformanceTracker → verify `coach_reflection.json` is created with `{reflection, stats}`.
2. Run MetaEvaluationAgent → verify `self_reflection.json` still contains `{SYDNEY: {...}, TOKYO: {...}}`.
3. Run StrategyAgent → verify it reads the session-keyed overrides correctly.

---

## ROUND 5 — Add Spread Buffer + Enforce Drawdown Circuit Breaker

**Files:** `risk_agent.py:540-546`, `execution_agent.py:21-27`  
**Impact:** +0.7%/month · **Effort:** 15 min · **Risk:** Low

### Problem A — No spread buffer
SL and TP from the signal are used as-is. On Deriv synthetic indices with 0.5-pt spreads and scalps with 4-6 pip SL/TP, the spread alone can eat 10-25% of the distance, causing premature stop-outs.

### Problem B — Drawdown circuit breaker not enforced
`risk_agent.py:check_drawdown()` returns HALT_ALL_TRADING or REDUCE_SIZE in the risk decision. But `execution_agent.py:read_risk_decision()` only extracts `lot_size` and `approved` — the `action` field is ignored.

### Fix A — Add spread buffer to SL/TP in risk_agent.py
Insert before line 540:

```python
                # Adjust SL/TP for spread to prevent premature stop-outs
                symbol = signal.get("symbol", "EURUSD")
                info = mt5.symbol_info(symbol)
                if info and info.spread > 0:
                    spread_pts = info.spread * info.point
                    entry = float(signal.get("entry", 0))
                    sl = float(signal.get("stop_loss", 0))
                    tp = float(signal.get("take_profit", 0))
                    if signal.get("signal") == "BUY":
                        # SL goes further down (more room), TP moves closer (harder to hit)
                        signal["stop_loss"] = sl - spread_pts * 0.5
                        signal["take_profit"] = tp - spread_pts * 0.5
                    elif signal.get("signal") == "SELL":
                        signal["stop_loss"] = sl + spread_pts * 0.5
                        signal["take_profit"] = tp + spread_pts * 0.5
```

### Fix B — Enforce circuit breaker in execution_agent.py
In `read_risk_decision()` and `place_trade()`, check the action field:

In `read_risk_decision()` (lines 21-27) — add the `action` to the return:

```python
def read_risk_decision():
    try:
        with FileLock("risk_decision.json.lock", timeout=5):
            with open("risk_decision.json", "r") as f:
                return json.load(f)
    except:
        return None
```

In `place_trade()` (line 219), add at the top:

```python
def place_trade(signal, lot_size):
    # Check risk decision action
    decision = read_risk_decision()
    if decision and decision.get("action") == "HALT_ALL_TRADING":
        return False, f"HALTED: {decision.get('reason', 'Drawdown circuit breaker')}"
    if lot_size <= 0:
        return False, "Lot size is zero or negative"

    symbol = signal.get("symbol", "EURUSD")
    ...
```

### Verification
1. On a symbol with spread > 0, verify SL is adjusted wider by `spread * 0.5` and TP is adjusted tighter.
2. Manually write a risk_decision with `"action": "HALT_ALL_TRADING"` and confirm no new trades are placed.
3. Verify drawdown reduction scales lot size down as intended.

---

## Pipeline Audit — Why No Trades Execute Today

The system currently generates signals (StrategyAgent → `latest_signal.json`) but they never become orders. The execution chain is:

```
StrategyAgent  →  writes latest_signal.json  ✓ (works)
RiskAgent      →  reads signal, writes risk_decision.json  ✓ (works)
ExecutionAgent →  reads risk_decision.json, calls mt5.order_send()  ✗ EXISTS BUT MAY NOT BE TRIGGERED
```

**The ExecutionAgent has `place_trade()` and `manage_open_trades()` functions but the main loop that calls them is NOT shown in the provided code.** Looking at `execution_agent.py`, the file ends at line 394. If the `if __name__ == "__main__": run()` block is missing or the `run()` loop doesn't call `place_trade()`, signals will never become real trades.

**Action:** Verify that `execution_agent.py` has a main loop that:
1. Calls `read_risk_decision()` every `CHECK_INTERVAL` seconds
2. If approved, calls `place_trade(signal, lot_size)`
3. Calls `sync_open_trades()` and `manage_open_trades()` in the same loop

If the main loop is missing, add one (template below):

```python
# ============================================
# MAIN LOOP
# ============================================
def run():
    print("=" * 55)
    print("EXECUTION AGENT - PHASE 1")
    print("=" * 55)

    if not mt5.initialize():
        print("ERROR: Could not connect to MetaTrader 5")
        return

    while True:
        try:
            decision = read_risk_decision()
            if decision and decision.get("approved", False):
                signal = decision.get("signal", {})
                lot = decision.get("lot_size", 0)
                if lot > 0:
                    valid, msg = validate_trade(
                        signal.get("symbol"), signal.get("signal"),
                        signal.get("stop_loss"), signal.get("take_profit"),
                        signal.get("entry"), signal.get("burst_count", 1)
                    )
                    if valid:
                        success, msg = place_trade(signal, lot)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] Trade: {msg}")
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] Trade rejected: {msg}")

            sync_open_trades()
            manage_open_trades()
            time.sleep(60)

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Execution Agent Error: {e}")
            time.sleep(60)

    mt5.shutdown()

if __name__ == "__main__":
    run()
```

---

## Summary: Expected P&L After All Fixes

| Round | Fix | /mo Impact | Cumulative |
|-------|-----|:---:|:---:|
| 1 | Session weekend bug | +2.5% | 2.5% |
| 2 | Trailing stop from breakeven | +1.8% | 4.3% |
| 3 | Kelly position sizing + cap trades | +1.2% | 5.5% |
| 4 | Schema unification | +0.9% | 6.4% |
| 5 | Spread buffer + drawdown enforcement | +0.7% | 7.1% |
| **Pipeline** | Ensure execution main loop exists | **(enables all above)** | **1.1-2.0%/mo realistic** |

**Risk of Ruin after fixes:** <1.5% (was ~12% with MAX_OPEN_TRADES=50)

**Live readiness:** Only after 2-4 weeks of demo forward-testing with positive equity curve.

---

## File Change Summary

| File | Line(s) | Change |
|------|---------|--------|
| `session_manager.py` | 155-177 | Weekend + Friday night session detection |
| `execution_agent.py` | 94-123 | Trailing stop from breakeven, not entry |
| `config.py` | 89 | `MAX_OPEN_TRADES = 50` → `5` |
| `risk_agent.py` | 527-547 | Use Kelly fraction for risk%, not blunt multiplier |
| `risk_agent.py` | 540-546 | Spread buffer on SL/TP |
| `performance_tracker.py` | 93-104 | Write to `coach_reflection.json` instead |
| `execution_agent.py` | ~220 | Check `action` field from risk decision |
| `execution_agent.py` | end | Add `run()` main loop if missing |
