#!/usr/bin/env python3
"""Send a profit-focused analysis query to Fable 5 via FCC proxy."""
import json, urllib.request, urllib.error, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from pathlib import Path

FCC_BASE = "http://127.0.0.1:8082"
FCC_AUTH = "freecc"
MODEL = "claude-fable-5"
TRADING_DIR = Path(r"C:\Users\Administrator\Desktop\ai_trading_lab-claude")

KEY_FILES = [
    "config.py", "orchestrator.py", "strategy_agent.py", "risk_agent.py",
    "execution_agent.py", "session_manager.py", "meta_evaluation_agent.py",
    "performance_tracker.py", "market_utils.py", "state_manager.py",
    "session_data.json", "account_info.json", "self_reflection.json",
]

MAX_FILE_CHARS = 5000

def read_code():
    parts = []
    for fname in KEY_FILES:
        p = TRADING_DIR / fname
        if p.exists():
            content = p.read_text(encoding="utf-8", errors="replace")
            if len(content) > MAX_FILE_CHARS:
                content = content[:MAX_FILE_CHARS] + f"\n... (truncated, {len(content)} total chars)"
            parts.append(f"─── {fname} ───\n{content}")
    return "=== TRADING SYSTEM CODE ===\n" + "\n\n".join(parts) + "\n\n=== END CODE ==="

code = read_code()
print(f"Loaded {len(KEY_FILES)} files ({len(code)} chars)")
print("Sending to Fable 5...\n")

PROMPT = f"""{code}

You have been given the complete source code of a multi-agent AI trading bot for MetaTrader 5 (Deriv broker). This system uses 11 concurrent Python agents communicating via JSON files + SQLite, with NVIDIA NIM AI for trading signal generation and a rule-based fallback.

## Your Mission

Analyze this trading system with one and only one goal: **profitability**. I need to understand exactly how this system makes (or fails to make) money.

Answer the following with brutal honesty — no flattery, no disclaimers about "not financial advice":

### 1. Profit Core
- What is the actual money-making mechanism? Walk through the full chain: data → signal → risk → execution → P&L.
- Where in this chain is profit generated vs lost?
- Is the system's win rate (currently showing 100% in self_reflection.json) realistic or a template artifact? What would a real win rate be for this strategy set?

### 2. Edge Analysis
- Does this system have a genuine statistical edge? Identify the exact strategies, indicators, and logic that produce positive expectancy.
- Which sessions (Sydney/Tokyo/London/NY) and symbols are most likely profitable? Why?
- The system uses 22 strategies split between micro-scalp (1min) and macro-swing (15min). Which approach has higher profit potential given the Deriv synthetic indices and forex pairs?

### 3. Risk & Money Management
- The RiskAgent uses Kelly Criterion, VaR/CVaR, and drawdown circuit breakers. Are the configured parameters (e.g., MAX_DRAWDOWN_PCT=15, MAX_DAILY_LOSS_PCT=5, Kelly fraction=0.25) appropriate for a $10k demo account?
- Are there exploitable risk loopholes? (e.g., the execution agent trailing stop starting when sl==0 regardless of profit)
- What is the expected risk of ruin over 1000 trades at current settings?

### 4. Critical Weaknesses
- The system has no live profitable trades (all trades in trades.log show "open" status, account profit is $0.00). Why? Identify the specific bugs or configuration issues preventing profitable trades.
- The SessionManager maps Friday >21 UTC to Sydney instead of WEEKEND (bug per prior review). How does this affect profitability?
- PerformanceTracker and MetaEvaluationAgent both write to self_reflection.json with different schemas — is this corrupting the self-optimization?

### 5. Action Plan
- Give me the **top 5 concrete changes** that would most dramatically improve profitability, ordered by impact.
- For each change, specify the exact file, line numbers, and code change needed.
- Estimate the expected P&L improvement per change.

### 6. Verdict
- On a scale of 1-10, rate this system's current profit potential.
- What would it take to reach an 8/10?
- Is this system worth running live, or should it go back to the drawing board?

Be specific. Reference exact line numbers and variable names from the code provided. This is a code review with profit as the only metric that matters."""

url = f"{FCC_BASE}/v1/messages"
data = json.dumps({"model": MODEL, "max_tokens": 8192, "stream": True, "messages": [{"role": "user", "content": PROMPT}]}).encode()
req = urllib.request.Request(url, data=data, headers={
    "Authorization": f"Bearer {FCC_AUTH}",
    "anthropic-version": "2023-06-01",
    "content-type": "application/json",
})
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

print("\n\n=== END OF FABLE 5 PROFIT ANALYSIS ===")
