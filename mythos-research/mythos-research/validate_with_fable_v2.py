#!/usr/bin/env python3
"""Send deep dive + execution plan to Fable 5 for validation — v2 with reliable save."""
import json, urllib.request, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

FCC_BASE = "http://127.0.0.1:8082"
FCC_AUTH = "freecc"
MODEL = "claude-fable-5"
BASE = r"C:\Users\Administrator\Videos\mythos-research"

deep_dive = open(os.path.join(BASE, "DEEP_DIVE_AI_TRADING.md"), encoding="utf-8").read()
exec_plan = open(os.path.join(BASE, "EXECUTION_PLAN.md"), encoding="utf-8").read()

MAX_DD = 15000
if len(deep_dive) > MAX_DD:
    deep_dive = deep_dive[:MAX_DD] + f"\n\n... (truncated, {len(deep_dive)} total chars)"

PROMPT = f"""I have a multi-agent AI trading bot for MetaTrader 5 (Deriv broker) that was previously rated 2.5/10 by you in an earlier analysis. I've done extensive research and written two documents:

1. **DEEP_DIVE_AI_TRADING.md** — A research document on state-of-the-art AI trading strategies compiled from arxiv papers, GitHub repos, practitioner guides, and community case studies.

2. **EXECUTION_PLAN.md** — A 5-round fix plan with exact line numbers and code changes, plus a pipeline audit.

I need you to validate BOTH documents before I apply any changes. Please analyze:

## A. Validate the DEEP DIVE
- Are there any factual errors in the research? (wrong paper citations, incorrect claims, outdated information)
- Are any of the cited strategies fundamentally flawed for Deriv synthetic indices or forex?
- Are there critical strategies I missed that should be added?
- Are any of the "proven" claims (e.g., "$3k/month Alpaca bot") realistically achievable or potentially exaggerated?

## B. Validate the EXECUTION PLAN
- Are any of the 5 fix rounds WRONG? (code errors, wrong file/line refs, missing edge cases)
- Will Round 1 (session weekend fix) actually prevent Friday 21-24 UTC from being mislabeled?
- Will Round 2 (trailing stop from breakeven) work correctly or introduce new bugs?
- Is the Kelly sizing in Round 3 correctly implemented?
- In Round 4, is writing to coach_reflection.json sufficient to resolve the schema war?
- Will Round 5's spread buffer over-adjust on tight 4-pip scalps?
- Is the "missing main loop" diagnosis correct? If the execution_agent.py already has a main loop, will adding a duplicate cause problems?

## C. Gap Analysis
- Are there contradictions between the deep dive research and the execution plan?
- Does the plan actually address the 5 critical weaknesses you identified earlier?
- What is the likelihood this plan achieves 7+/10?
- What would you add, remove, or change?

## D. Verdict
Rate each document (A-F) and the overall plan (1-10) for correctness and likelihood of success.

=== DEEP_DIVE_AI_TRADING.md ===
{deep_dive}

=== END DEEP DIVE ===

=== EXECUTION_PLAN.md ===
{exec_plan}

=== END EXECUTION PLAN ===

Be brutally honest. If something is wrong, say so. If I'm on the right track, confirm it. I need a confidence check before modifying the running system."""

url = f"{FCC_BASE}/v1/messages"
data = json.dumps({"model": MODEL, "max_tokens": 8192, "stream": True, "messages": [{"role": "user", "content": PROMPT}]}).encode()
req = urllib.request.Request(url, data=data, headers={
    "Authorization": f"Bearer {FCC_AUTH}",
    "anthropic-version": "2023-06-01",
    "content-type": "application/json",
})
print("Sending deep dive + execution plan to Fable 5 for validation...\n")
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

# Save to file (write-only, no read needed)
outpath = os.path.join(BASE, "fable_validation_feedback.txt")
try:
    with open(outpath, "w", encoding="utf-8", newline="") as f:
        f.write(full)
    print(f"\n\n=== SAVED OK: {outpath} ({len(full)} chars) ===")
except Exception as e:
    print(f"\n\n=== SAVE FAILED: {e} ===")
    # fallback: write to temp
    fallback = os.path.join(os.environ.get("TEMP", BASE), "fable_validation_feedback.txt")
    with open(fallback, "w", encoding="utf-8") as f:
        f.write(full)
    print(f"=== SAVED TO FALLBACK: {fallback} ===")
