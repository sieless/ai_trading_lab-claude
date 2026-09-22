#!/usr/bin/env python3
"""Send 95% success rate research + project questions to Fable 5 for extended review."""
import json, urllib.request, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

FCC_BASE = "http://127.0.0.1:8082"
FCC_AUTH = "freecc"
MODEL = "claude-fable-5"
BASE = r"C:\Users\Administrator\Videos\mythos-research"

PROMPT = """I am working on a multi-agent AI trading bot for Deriv (MetaTrader 5) synthetic indices and forex. The project currently scores ~6.5/10 and has a pipeline working end-to-end (Signal → Risk → Execution → P&L). I need to understand what it would take to reach a 95% success rate on trades.

## What I've Researched

Here's what I found about 95% success rates in AI trading:

### What "95% Success Rate" Means
1. **Digit/Binary Trading**: Nextrader claims 95%+ pattern recognition accuracy on Deriv digit contracts using RSI/stride detection on 50-500 digit history. But this is for 1-second contracts — very different from our swing/scalp strategy.
2. **General Trading**: The best Forex bots achieve 70-75% win rates (one XAUUSD bot achieved 70% over 740 trades in a prop firm simulation). 95% would be exceptional for ANY market.
3. **AI Trading Agents**: TradingAgents (UCLA/MIT) shows superior Sharpe ratios but doesn't report 95% win rates — they optimize for cumulative return, not win rate.
4. **The Gap**: 95% win rate ≠ profitable. A bot can win 95% of trades but lose money if the 5% losing trades are catastrophic. Success rate must be paired with risk-reward ratio.

### What's Needed for 95% on Our Project

Based on GitHub research of 24/7 autonomous trading bots, the following patterns are critical:

| Cap | What It Means | Our Status |
|-----|--------------|------------|
| Multi-strategy diversity | Different strategies per asset class (mean rev for synthetics, momentum for crypto, trend for forex) | ✅ Strategy router exists |
| Multi-agent consensus | Bull/Bear debate with weighted voting | ✅ Debate graph exists |
| Regime detection | ADX/BB_width/ATR-based switching | ✅ RegimeAdapter exists (underused) |
| Active trade management | Time exit, stalled detection, partial TP, per-trade DD stop | ✅ All implemented |
| Risk gates | Daily loss limit, position cap, drawdown halt | ✅ Implemented |
| Self-improving thresholds | Win rate adaptively adjusts confidence thresholds | ❌ Missing |
| Continuous backtesting | Walk-forward validation, not just historical | ✅ Backtest engine exists |
| Heartbeat + watchdog | Auto-restart on crash, health monitoring | ✅ Implemented |
| Circuit breaker | HALT_ALL_TRADING on DD exceed | ✅ Now implemented |
| Remote stop / pause | Telegram/flag file to halt trading | ✅ Paused file exists |
| Idempotent orders | Prevent duplicate orders | ✅ Implemented |

### What's Missing That Prevents 95%

1. **Self-improving confidence** — The system doesn't adapt its confidence thresholds based on recent performance. It uses static values (min_confidence=60-70%). Charles Bot auto-tightens/loosens confidence based on win rate.
2. **Walk-forward validation before every deployment** — We can't verify 95% without running the strategy against 12+ months of unseen data first.
3. **Per-symbol parameter optimization** — Each synthetic index (Vol75, Vol50, Boom500, Crash500) needs its own TP/SL/timeframe parameters. Currently we use session-level parameters.
4. **Loss cut learning** — The system doesn't analyze which trades lose and WHY, then adjust strategy parameters to avoid those patterns.
5. **Correlation-aware position sizing** — If EURUSD and Vol75 are both being traded and they correlate, a USD move affects both simultaneously. We need net exposure limits.
6. **Market regime memory** — The system should remember which strategies worked in which regimes and prefer those strategies going forward.

---

## Questions for Fable 5 — Please Answer Each One Specifically

**Q1: Is 95% win rate realistic for Deriv synthetic indices (Vol75/Boom/Crash) trading M1-M5 timeframes?**
Be honest — do the math based on typical spread, slippage, and the stochastic nature of synthetic indices (RNG-based). What win rate is actually achievable with our current strategy set?

**Q2: What would it take to get from our current ~6.5/10 to 95% success rate?**
List the top 5 things that would have the biggest impact, in order. Be specific about what each requires (code changes, infrastructure, data).

**Q3: Is the gap between 70% (best Forex bots) and 95% (digit bots) due to market structure or strategy quality?**
Deriv synthetics are RNG-based with 24/7 trading and no news events. Do they have different statistical properties than forex that make 95% more or less achievable?

**Q4: What's the difference between "win rate" and "success rate" in trading?**
Should we optimize for win rate (percentage of winning trades) or for expectancy (net profit per trade)? Which matters more for our $10k demo account?

**Q5: What does the self-improving loop look like in production bots that achieve 95%+?**
Specifically: How do they track recent performance, adjust thresholds, and validate that changes are improvements (not overfitting)?

**Q6: Is there any specific tool, pattern, or architecture pattern from the GitHub repos (TradingAgents, Polymarket Auto Trader, Charles Bot, etc.) that we should adopt to close the gap to 95%?**
Be specific — give exact file/function names or patterns.

**Q7: What would a 95% success rate mean for our project's P&L on $10k demo?**
If 95% of trades win with average 1.5:1 RR, what's the monthly return? If 95% of trades win but the 5% losses are 3:1 against us, what happens?

**Q8: Should we focus on 95% win rate OR 95% of the infrastructure needed for reliable operation?**
Which has higher priority? A system that wins 70% of trades but never crashes? Or a system that wins 95% but occasionally has gaps?

---

Be brutally honest. Reference the actual project codebase where relevant. This is about setting realistic targets and understanding the gap to close."""

url = f"{FCC_BASE}/v1/messages"
data = json.dumps({"model": MODEL, "max_tokens": 8192, "stream": True, "messages": [{"role": "user", "content": PROMPT}]}).encode()
req = urllib.request.Request(url, data=data, headers={
    "Authorization": f"Bearer {FCC_AUTH}",
    "anthropic-version": "2023-06-01",
    "content-type": "application/json",
})
print("Sending 95% success rate research + project questions to Fable 5...\n")
resp = urllib.request.urlopen(req, timeout=300)
buffer = ""
full = ""
for chunk in resp:
    buffer += chunk.decode("utf-8", errors="replace")
    while "\n" in buffer:
        line, buffer = buffer.split("\n", 1)
        if line.startswith("data: "):
            payload = line[6:].strip()
            if payload == "[DONE]":
                continue
            try:
                evt = json.loads(payload)
                if evt.get("type") == "content_block_delta":
                    delta = evt.get("delta", {})
                    if delta.get("type") == "text_delta":
                        t = delta.get("text", "")
                        full += t
                        print(t, end="", flush=True)
            except json.JSONDecodeError:
                pass
print()

outpath = os.path.join(BASE, "fable_95pct_review.txt")
with open(outpath, "w", encoding="utf-8") as f:
    f.write(full)
print(f"\n\n=== Saved to {outpath} ===")
