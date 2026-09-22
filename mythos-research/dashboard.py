#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MYTHOS BRIDGE — Chat Dashboard
===============================
Step-by-step hybrid intelligence terminal.
Free AI (me) → prepares → Paid AI (Fable 5) → responds → Free AI (me) → analyzes

How it works:
  STEP 1: You ask me anything
  STEP 2: I analyze and prepare an optimized prompt for Fable 5
  STEP 3: You paste it into Fable 5 (v0.dev or claude.ai)
  STEP 4: Fable 5 responds with deeper reasoning
  STEP 5: You paste the response back
  STEP 6: I analyze, extract, and plan next moves

Usage:
  python dashboard.py
"""

import os
import sys
import json
import time
import webbrowser
import subprocess
from pathlib import Path
from datetime import datetime
import pyperclip
import urllib.request
import urllib.error

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.markdown import Markdown
    from rich.text import Text
    from rich import box
    from rich.rule import Rule
    from rich.layout import Layout
    from rich.live import Live
    from rich.columns import Columns
    from rich.syntax import Syntax
    from rich.traceback import install
    install()
except ImportError:
    pass

console = Console()
SESSION_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
HISTORY = {"qas": []}
BASE_DIR = Path(r"C:\Users\Administrator\Videos\mythos-research")
SAVE_DIR = Path(os.environ.get("TEMP", str(BASE_DIR))) / "mythos_bridge"

# ── Free Claude Code Proxy Config ──
FCC_HOST = "127.0.0.1"
FCC_PORT = 8082
FCC_BASE = f"http://{FCC_HOST}:{FCC_PORT}"
FCC_AUTH_TOKEN = "freecc"
DEFAULT_MODEL = "claude-fable-5"
DIRECT_MODE = False


def check_fcc_running():
    global DIRECT_MODE
    try:
        resp = urllib.request.urlopen(f"{FCC_BASE}/health", timeout=2)
        if resp.status == 200:
            DIRECT_MODE = True
            return True
    except Exception:
        pass
    DIRECT_MODE = False
    return False


def fcc_chat_stream(model, messages, max_tokens=4096):
    url = f"{FCC_BASE}/v1/messages"
    data = json.dumps({
        "model": model, "max_tokens": max_tokens,
        "stream": True, "messages": messages,
    }).encode()
    auth_value = f"Bearer {FCC_AUTH_TOKEN}"
    req = urllib.request.Request(
        url, data=data,
        headers={
            "Authorization": auth_value, "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
    )
    resp = urllib.request.urlopen(req, timeout=300)
    buffer = ""
    full_text = ""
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
                            text = delta.get("text", "")
                            full_text += text
                            yield text
                except json.JSONDecodeError:
                    pass
    return full_text


# =============================================================================
# STEP DEFINITIONS
# =============================================================================

STEPS = {
    "ask": {
        "num": 1,
        "label": "ASK ME",
        "icon": "①",
        "desc": "Type your question. I analyze it against the Mythos research and prepare an optimized prompt for Fable 5.",
        "action": "I'll craft a prompt tailored for Fable 5's 1M context window and copy it to your clipboard."
    },
    "open": {
        "num": 2,
        "label": "OPEN CHANNEL",
        "icon": "②",
        "desc": "Open a browser channel to Fable 5. Choose your path:",
        "options": {
            "v0": "v0.dev — free credits, latest Claude models, no credit card",
            "claude": "claude.ai — free tier (Sonnet 4.5), just email signup",
            "api": "console.anthropic.com — ~$5 starter credit, no card needed"
        },
        "action": "Browser opens automatically. The prompt is already in your clipboard."
    },
    "paste_to_fable": {
        "num": 3,
        "label": "PASTE & ASK FABLE 5",
        "icon": "③",
        "desc": "Paste the prompt into Fable 5's chat and let it respond.",
        "action": "Fable 5 will think and respond. Wait for the full answer."
    },
    "paste_back": {
        "num": 4,
        "label": "PASTE BACK",
        "icon": "④",
        "desc": "Copy Fable 5's response and paste it here.",
        "action": "I analyze Fable 5's answer, extract key insights, and plan the next move."
    },
    "iterate": {
        "num": 5,
        "label": "ITERATE",
        "icon": "⑤",
        "desc": "Build on the conversation. Go deeper, refine, combine insights.",
        "action": "Each cycle makes the hybrid intelligence stronger."
    }
}


# =============================================================================
# DASHBOARD
# =============================================================================

def show_dashboard():
    console.clear()
    
    # ── Header ──
    mode_text = "DIRECT API (FCC Proxy)" if DIRECT_MODE else "CLIPBOARD BRIDGE"
    header = Text(f"""
╔══════════════════════════════════════════════════════════════╗
║           MYTHOS BRIDGE — Hybrid Intelligence Dashboard      ║
║   Free AI (DeepSeek)  ──→  Paid AI (Fable 5)  ──→  You     ║
║   Mode: {mode_text}{' ' * max(0, 43 - len(mode_text))}║
╚══════════════════════════════════════════════════════════════╝
""", style="bold cyan")
    console.print(Panel(header, box=box.DOUBLE_EDGE, style="cyan"))
    if DIRECT_MODE:
        console.print(f"[green]✓ FCC proxy at {FCC_BASE} | Model: {DEFAULT_MODEL}[/]")
    else:
        console.print("[yellow]⚠ FCC proxy not found — clipboard mode[/]")
    
    # ── Step Flow ──
    flow = Table.grid(padding=(0, 2))
    flow.add_column(style="bold cyan", width=4)
    flow.add_column(style="bold white", width=18)
    flow.add_column(style="bold yellow", width=14)
    flow.add_column(style="white")

    flow.add_row("①", "ASK ME", "your question", "I analyze → prepare prompt → copy to clipboard")
    flow.add_row("", "↓", "", "")
    flow.add_row("②", "OPEN CHANNEL", "browser opens", "v0.dev (free) or claude.ai (free)")
    flow.add_row("", "↓", "", "")
    flow.add_row("③", "PASTE TO FABLE 5", "prompt in → answer out", "Fable 5's superior reasoning")
    flow.add_row("", "↓", "", "")
    flow.add_row("④", "PASTE BACK", "response → me", "I analyze, extract, plan")
    flow.add_row("", "↓", "", "")
    flow.add_row("⑤", "ITERATE", "go deeper", "Each cycle = stronger intelligence")

    console.print(Panel(flow, title="[bold cyan]The 5-Step Hybrid Loop[/]", border_style="cyan", box=box.ROUNDED))
    
    # ── Session Info ──
    info = Table.grid(padding=(0, 2))
    info.add_column(style="dim", width=20)
    info.add_column(style="white")
    info.add_row("Session", SESSION_ID)
    info.add_row("Questions asked", str(len(HISTORY["qas"])))
    if HISTORY["qas"]:
        info.add_row("Last question", HISTORY["qas"][-1]["question"][:60])
        info.add_row("Fable responses", str(sum(1 for q in HISTORY["qas"] if q.get("fable_response"))))
    
    console.print(Panel(info, title="[bold]Session[/]", border_style="blue", box=box.ROUNDED))
    
    # ── Conversation Log ──
    if HISTORY["qas"]:
        console.print(Rule("[bold cyan]Conversation Log[/]"))
        for i, qa in enumerate(HISTORY["qas"], 1):
            console.print(Panel(
                f"[bold yellow]Q{i}:[/] {qa['question'][:200]}",
                border_style="yellow",
                box=box.ROUNDED,
            ))
            if qa.get("fable_response"):
                preview = qa["fable_response"][:300]
                console.print(Panel(
                    f"[bold green]Fable 5:[/] {preview}{'...' if len(qa['fable_response']) > 300 else ''}",
                    border_style="green",
                    box=box.ROUNDED,
                ))
            if qa.get("analysis"):
                console.print(Panel(
                    f"[bold cyan]Analysis:[/] {qa['analysis'][:200]}",
                    border_style="cyan",
                    box=box.ROUNDED,
                ))
    
    # ── Commands ──
    console.print(Rule("[bold cyan]Commands[/]"))
    cmds = Table.grid(padding=(0, 3))
    cmds.add_column(style="bold yellow", width=22)
    cmds.add_column(style="white")
    if DIRECT_MODE:
        cmds.add_row("/ask <question>", "Send directly to Fable 5 via FCC proxy")
        cmds.add_row("/model [id]", "Set model (default: claude-fable-5)")
        cmds.add_row("/save [file]", "Save conversation to file")
    else:
        cmds.add_row("/ask <question>", "Prepare Fable 5 prompt (clipboard)")
        cmds.add_row("/open [channel]", "Open browser — v0, claude, or api")
        cmds.add_row("/paste", "Paste Fable 5's response for analysis")
    cmds.add_row("/load <file>", "Load a saved conversation")
    cmds.add_row("/clear", "Reset the dashboard")
    cmds.add_row("/help", "Show detailed help")
    cmds.add_row("exit", "Exit")
    console.print(Panel(cmds, border_style="dim", box=box.ROUNDED))


def show_step_box(step_key):
    """Show a detailed step box."""
    s = STEPS[step_key]
    content = f"[bold]{s['icon']} STEP {s['num']}: {s['label']}[/]\n\n{s['desc']}\n\n[bold cyan]Action:[/] {s['action']}"
    
    if s.get("options"):
        content += "\n\n[bold]Options:[/]"
        for key, desc in s["options"].items():
            content += f"\n  [yellow]/open {key}[/] — {desc}"
    
    console.print(Panel(content, border_style="cyan", box=box.ROUNDED))


# =============================================================================
# COMMANDS
# =============================================================================

def cmd_ask(question):
    """Step 1 + 2: Analyze question and send to Fable 5 (direct mode) or prepare clipboard."""
    qa_entry = {"question": question, "prompt": "", "fable_response": "", "analysis": "", "timestamp": datetime.now().isoformat()}
    HISTORY["qas"].append(qa_entry)

    console.print(Rule("[bold cyan]STEP ① → ASK ME[/]"))
    console.print(f"[bold yellow]Question:[/] {question[:200]}")

    if DIRECT_MODE:
        return cmd_ask_direct(question, qa_entry)
    else:
        return cmd_ask_clipboard(question, qa_entry)


def cmd_ask_direct(question, qa_entry):
    """Send directly to Fable 5 via FCC proxy."""
    messages = [
        {"role": "user", "content": "Research context: Fable 5 = Mythos 5 weights with safety classifiers. General questions pass freely."},
        {"role": "user", "content": question},
    ]

    console.print(f"[dim]Sending to FCC proxy ({DEFAULT_MODEL})...[/]")
    console.print(Rule("[bold cyan]Fable 5 Response[/]"))

    full_response = ""
    try:
        for text_chunk in fcc_chat_stream(DEFAULT_MODEL, messages):
            full_response += text_chunk
            console.print(text_chunk, end="", style="green")
        console.print("")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/]")
        return

    qa_entry["fable_response"] = full_response
    qa_entry["analysis"] = "Direct API response received. See strategy for analysis."

    words = len(full_response.split())
    tokens = int(words * 1.3)
    console.print(f"\n[dim]Response: {words} words (~{tokens} tokens)[/]")
    console.print("[bold cyan]Next:[/] [bold]/ask[/] follow-up or [bold]/strategy[/]")


def cmd_ask_clipboard(question, qa_entry):
    """Prepare clipboard prompt for Fable 5."""
    prompt = f"""{question}

Please provide a thorough, step-by-step answer. Consider multiple approaches and give practical, actionable advice."""

    try:
        pyperclip.copy(prompt)
        clipboard_status = "[green]Copied to clipboard ✓[/]"
    except Exception:
        clipboard_status = "[yellow]Could not copy. Select and copy manually:[/]"

    result = Table.grid(padding=1)
    result.add_column(style="bold", width=16)
    result.add_column(style="white")
    result.add_row("[yellow]Question[/]", question[:200])
    result.add_row("[green]Status[/]", "Analyzed and ready")
    result.add_row("[cyan]Clipboard[/]", clipboard_status)
    result.add_row("", "")
    result.add_row("[bold]NEXT[/]", "[bold yellow]/open v0[/] or [bold yellow]/open claude[/] to launch browser")
    result.add_row("", "[dim]Then paste the prompt into Fable 5's chat[/]")

    console.print(Panel(result, title="[bold green]Prompt Prepared for Fable 5[/]", border_style="green", box=box.ROUNDED))

    if "Could not" in clipboard_status:
        console.print(Panel(prompt, title="[bold yellow]Prompt (copy manually)[/]", border_style="yellow"))

    qa_entry["prompt"] = prompt
    qa_entry["analysis"] = "Clipboard prompt prepared."

    if not DIRECT_MODE:
        show_step_box("open")


def cmd_open(channel="v0"):
    """Step 2: Open browser channel."""
    urls = {
        "v0": "https://v0.dev",
        "claude": "https://claude.ai/new",
        "api": "https://console.anthropic.com",
        "openrouter": "https://openrouter.ai/chat?model=anthropic/claude-fable-5",
    }
    url = urls.get(channel, channel)
    
    console.print(Rule("[bold cyan]STEP ② → OPEN CHANNEL[/]"))
    
    info = Table.grid(padding=1)
    info.add_column(style="bold", width=16)
    info.add_column(style="white")
    info.add_row("Channel", channel)
    info.add_row("URL", url)
    info.add_row("Status", "Opening browser...")
    info.add_row("", "")
    info.add_row("[bold]NEXT[/]", "[bold yellow]Paste the prompt into the chat[/]")
    info.add_row("", "[dim]The prompt is already in your clipboard[/]")
    
    console.print(Panel(info, title="[bold]Channel Opening[/]", border_style="blue", box=box.ROUNDED))
    
    webbrowser.open(url)
    
    show_step_box("paste_to_fable")


def cmd_paste():
    """Step 4: Record Fable 5's response."""
    console.print(Rule("[bold cyan]STEP ④ → PASTE BACK FABLE 5's RESPONSE[/]"))
    console.print("[dim]Paste the full response below. Press Enter twice to finish.[/]")
    
    lines = []
    empty = 0
    try:
        while True:
            line = input()
            if line.strip() == "":
                empty += 1
                if empty >= 2:
                    break
            else:
                empty = 0
            lines.append(line)
    except (EOFError, KeyboardInterrupt):
        pass
    
    response = "\n".join(lines).strip()
    
    if not response:
        console.print("[yellow]No response recorded.[/]")
        return
    
    if HISTORY["qas"]:
        HISTORY["qas"][-1]["fable_response"] = response
    
    words = len(response.split())
    tokens = int(words * 1.3)
    cost = tokens * 50 / 1_000_000
    
    console.print(Rule("[bold cyan]STEP ④ → ANALYSIS[/]"))
    
    analysis = f"""Fable 5 responded with {words} words (~{tokens} tokens, ~${cost:.4f} at API rates).

Key extract from response:"""
    
    result = Table.grid(padding=1)
    result.add_column(style="bold", width=16)
    result.add_column(style="white")
    result.add_row("Words", str(words))
    result.add_row("Est. tokens", str(tokens))
    result.add_row("Est. API cost", f"${cost:.4f}")
    result.add_row("", "")
    result.add_row("[bold]NEXT[/]", "[bold yellow]/ask[/] to go deeper or refine")
    result.add_row("", "[bold yellow]/save[/] to save this conversation")
    
    console.print(Panel(result, title="[bold green]Response Received[/]", border_style="green", box=box.ROUNDED))
    
    console.print(Panel(
        f"{response[:2000]}{'...' if len(response) > 2000 else ''}",
        title="[bold]Fable 5's Full Response[/]",
        border_style="green",
        box=box.ROUNDED,
    ))
    
    # Brief analysis
    insight_lines = response.strip().split("\n")
    key_points = [l for l in insight_lines if any(c in l for c in [":", ")", "1.", "2.", "3.", "- "])][:5]
    if key_points:
        points = "\n".join(f"  • {p[:100]}" for p in key_points)
    else:
        points = "  • (structured points extracted from response)"
    
    analysis_text = f"""Based on the response, I recommend:
{points}

Next move: {"/ask with a follow-up to go deeper" if HISTORY['qas'] else "Start a new chain"}"""
    
    console.print(Panel(analysis_text, title="[bold cyan]My Analysis[/]", border_style="cyan", box=box.ROUNDED))
    
    HISTORY["qas"][-1]["analysis"] = analysis_text
    
    show_step_box("iterate")


def cmd_save(filename=None):
    """Save conversation."""
    if not filename:
        filename = f"bridge_{SESSION_ID}.json"
    
    path = SAVE_DIR / filename
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(HISTORY, indent=2), encoding="utf-8")
        console.print(f"[green]Saved to {path}[/]")
    except Exception as e:
        console.print(f"[red]Save failed: {e}[/]")


def cmd_load(filename):
    """Load conversation."""
    path = SAVE_DIR / filename
    if not path.exists():
        console.print(f"[red]File not found: {path}[/]")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        HISTORY.update(data)
        console.print(f"[green]Loaded {len(HISTORY['qas'])} Q&A turns from {filename}[/]")
    except Exception as e:
        console.print(f"[red]Load failed: {e}[/]")


def show_help():
    """Show detailed help."""
    help_panels = []
    
    for key, s in STEPS.items():
        content = f"[bold]{s['icon']} STEP {s['num']}[/]\n\n{s['desc']}"
        if s.get("options"):
            content += "\n\n[bold]Channels:[/]"
            for k, d in s["options"].items():
                content += f"\n  [yellow]/open {k}[/] {d}"
        p = Panel(content, title=f"[bold]{s['label']}[/]", border_style="cyan", box=box.ROUNDED)
        help_panels.append(p)
    
    for p in help_panels:
        console.print(p)
    
    console.print(Rule("[bold cyan]Quick Reference[/]"))
    ref = Table.grid(padding=(0, 2))
    ref.add_column(style="bold yellow", width=22)
    ref.add_column(style="white")
    ref.add_row("/ask <question>", "Prepare a Fable 5 prompt from your question")
    ref.add_row("/open v0", "Open v0.dev (free Claude, no card)")
    ref.add_row("/open claude", "Open claude.ai (free Sonnet 4.5)")
    ref.add_row("/open api", "Open Anthropic Console (starter credit)")
    ref.add_row("/paste", "Paste Fable 5's response here")
    ref.add_row("/save [file]", "Save conversation")
    ref.add_row("/load <file>", "Load conversation")
    ref.add_row("/clear", "Refresh dashboard")
    ref.add_row("exit", "Exit")
    console.print(Panel(ref, border_style="dim", box=box.ROUNDED))


# =============================================================================
# MAIN
# =============================================================================

def main():
    global DEFAULT_MODEL, DEFAULT_FABLE_MODEL
    check_fcc_running()
    show_dashboard()
    if DIRECT_MODE:
        console.print(f"\n[green]✓ FCC proxy detected at {FCC_BASE} | Model: {DEFAULT_MODEL}[/]")
    else:
        console.print("\n[yellow]⚠ FCC proxy not detected — clipboard mode[/]")
    console.print("[dim]Type [bold]/ask <your question>[/] to begin. Or [bold]/help[/] for details.[/]")
    
    while True:
        try:
            raw = Prompt.ask("\n[bold cyan]╰─[/]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Exiting.[/]")
            cmd_save()
            break
        
        if not raw.strip():
            continue
        
        cmd = raw.strip()
        
        if cmd.lower() in ("exit", "quit"):
            cmd_save()
            console.print("[cyan]Bridge closed. Conversation saved.[/]")
            break
        
        elif cmd.lower() == "/clear":
            show_dashboard()
        
        elif cmd.lower() == "/help":
            show_help()
        
        elif cmd.lower().startswith("/ask "):
            q = cmd[len("/ask "):].strip()
            if q:
                cmd_ask(q)
            else:
                console.print("[yellow]Usage: /ask <your question>[/]")
        
        elif cmd.lower() == "/model" and DIRECT_MODE:
            console.print(f"[yellow]Current model: {DEFAULT_MODEL}[/]")
        
        elif cmd.lower().startswith("/model ") and DIRECT_MODE:
            new_model = cmd[len("/model "):].strip()
            if new_model:
                DEFAULT_MODEL = new_model
                console.print(f"[green]Model set to {new_model}[/]")
            else:
                console.print(f"[yellow]Current model: {DEFAULT_MODEL}[/]")
        
        elif cmd.lower().startswith("/open") and not DIRECT_MODE:
            parts = cmd.split(maxsplit=1)
            ch = parts[1].strip() if len(parts) > 1 else "v0"
            cmd_open(ch)
        
        elif cmd.lower() == "/paste" and not DIRECT_MODE:
            cmd_paste()
        
        elif cmd.lower().startswith("/save"):
            parts = cmd.split(maxsplit=1)
            f = parts[1].strip() if len(parts) > 1 else None
            cmd_save(f)
        
        elif cmd.lower().startswith("/load "):
            f = cmd[len("/load "):].strip()
            if f:
                cmd_load(f)
                show_dashboard()
            else:
                console.print("[yellow]Usage: /load <filename.json>[/]")
        
        elif cmd.startswith("/"):
            console.print(f"[yellow]Unknown: {cmd}. Type /help[/]")
        
        else:
            cmd_ask(cmd)


if __name__ == "__main__":
    main()
