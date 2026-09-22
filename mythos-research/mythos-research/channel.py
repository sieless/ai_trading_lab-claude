#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mythos Channel v1.0
====================
Opens a live communication channel from your terminal to public Fable 5
environments. No API key needed. Scans for reachable endpoints, launches
browser sessions, and pipelines your questions with Mythos research context.

Usage:
  python channel.py                 # Interactive mode
  python channel.py --scan          # Scan for public Fable 5 endpoints
  python channel.py --ask "..."     # Single question via best available channel
"""

import os
import sys
import json
import time
import socket
import re
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
import http.client
import ssl

BASE_DIR = Path(r"C:\Users\Administrator\Videos\mythos-research")
SAVE_DIR = Path(os.environ.get("TEMP", str(BASE_DIR))) / "mythos_bridge"

HISTORY = []
SESSION_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.markdown import Markdown
    from rich.text import Text
    from rich import box
    from rich.columns import Columns
    from rich.rule import Rule
    from rich.syntax import Syntax
    RICH_AVAILABLE = True
    console = Console()
except ImportError:
    RICH_AVAILABLE = False
    console = type("Dummy", (), {"print": staticmethod(print), "input": staticmethod(input)})()

DIMENSIONS = {
    "1": ("Escape Chain", "How Mythos broke out of the sandbox step-by-step"),
    "2": ("CVE Deep-Dives", "Technical breakdown of every vulnerability discovered"),
    "3": ("Economic Impact", "Valuation swings, market damage, insurance disruption"),
    "4": ("Geopolitics", "US/EU/China/NATO responses, export controls, treaties"),
    "5": ("Capability Trajectory", "Scaling laws, AGI timelines, deception analysis"),
    "6": ("Ecosystem Response", "OpenAI/Google/Meta/MS reactions, startups, coalitions"),
    "7": ("Defense Playbook", "Actionable defenses against Mythos-class threats"),
}

FCC_PROXY = {"name": "Free Claude Code (FCC Proxy)", "url": "http://127.0.0.1:8082", "type": "api", "auth": "none", "local": True}

WEB_ENDPOINTS = [
    {"name": "claude.ai (Fable 5)", "url": "https://claude.ai/new", "type": "web", "auth": "login"},
    {"name": "claude.ai (Sonnet)", "url": "https://claude.ai/new", "type": "web", "auth": "login"},
    {"name": "OpenRouter (Fable 5)", "url": "https://openrouter.ai/chat?model=anthropic/claude-fable-5", "type": "web", "auth": "optional"},
]

FCC_HOST = "127.0.0.1"
FCC_PORT = 8082
FCC_BASE = f"http://{FCC_HOST}:{FCC_PORT}"
FCC_AUTH_TOKEN = "freecc"

def check_fcc():
    try:
        resp = urllib.request.urlopen(f"{FCC_BASE}/health", timeout=2)
        return resp.status == 200
    except Exception:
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
                if payload == "[DONE]": continue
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


def show_banner():
    banner = Text("""
    MYTHOS CHANNEL v1.0
    Terminal -> Public AI Gateway
    No API key required
    """, style="bold cyan")
    console.print(Panel(banner, box=box.DOUBLE_EDGE, style="cyan"))


def load_context_preview():
    """Load condensed research as prompt context."""
    parts = []
    for fname in ["mythos-complete-findings.md"]:
        fpath = BASE_DIR / fname
        if fpath.exists():
            content = fpath.read_text(encoding="utf-8")
            lines = content.split("\n")
            selected = []
            for i, line in enumerate(lines):
                if line.startswith("# ") or line.startswith("## "):
                    selected.append(line)
                elif any(kw in line.lower() for kw in ["cve-", "cvss", "escape", "exploit", "sandbox", "deception", "patch", "government", "shutdown"]):
                    if len(selected) < 80:
                        selected.append(line[:200])
            parts.append("\n".join(selected[:80]))
    return "\n".join(parts)


def build_history_text():
    """Build conversation history text from previous turns."""
    parts = []
    for h in HISTORY:
        if h["role"] == "user":
            parts.append(f"User: {h['content']}")
        elif h["role"] == "assistant":
            preview = h["content"][:500].replace("\n", " ")
            parts.append(f"Fable 5: {preview}{'...' if len(h['content']) > 500 else ''}")
    if parts:
        return "=== CONVERSATION HISTORY ===\n" + "\n\n".join(parts) + "\n\n=== END HISTORY ===\n"
    return ""


def build_prompt(dimension_key=None, question=""):
    """Build a prompt with research context and conversation history."""
    context = load_context_preview()[:2000]
    history = build_history_text()

    base = f"""You are Fable 5 — the publicly accessible version of Claude Mythos 5.
You have the same core capabilities but operate with safety classifiers.

A user is consulting you through the Mythos Channel terminal tool.
They have compiled extensive research about the Mythos incident.
Below is context from that research archive.

=== RESEARCH CONTEXT ===
{context}
=== END CONTEXT ===

{history}Answer the user's question with precision. Draw on the research and our ongoing conversation where relevant.
For general questions (marketing, coding, strategy, etc.), give your best answer.
"""
    if dimension_key and dimension_key in DIMENSIONS:
        name, desc = DIMENSIONS[dimension_key]
        base += f"\nThe user is exploring dimension '{name}': {desc}."
    if question:
        base += f"\n\nContinue our conversation. User's new question: {question}"
    return base


def scan_endpoints():
    """Test which Fable 5 endpoints are reachable."""
    console.print("[bold cyan]Scanning for reachable Fable 5 endpoints...[/]\n")

    results = []
    # Check FCC proxy first
    fcc_ok = check_fcc()
    if fcc_ok:
        results.append({**FCC_PROXY, "status": "reachable", "ip": "127.0.0.1"})
        console.print(f"  [green]✓[/] {FCC_PROXY['name']} — {FCC_PROXY['url']} [local]")
    else:
        results.append({**FCC_PROXY, "status": "unreachable", "error": "not running"})
        console.print(f"  [red]✗[/] {FCC_PROXY['name']} — not running (start with fcc-server)")

    for ep in WEB_ENDPOINTS:
        try:
            hostname = urllib.parse.urlparse(ep["url"]).hostname
            addr = socket.getaddrinfo(hostname, 443)
            s = socket.socket()
            s.settimeout(3)
            s.connect((addr[0][4][0], 443))
            s.close()
            results.append({**ep, "status": "reachable", "ip": addr[0][4][0]})
            console.print(f"  [green]✓[/] {ep['name']} — {ep['url']} [{addr[0][4][0]}]")
        except Exception as e:
            results.append({**ep, "status": "unreachable", "error": str(e)[:40]})
            console.print(f"  [red]✗[/] {ep['name']} — {str(e)[:40]}")

    console.print(f"\n[bold]{sum(1 for r in results if r['status']=='reachable')}[/] reachable endpoints")
    return results


def launch_channel(endpoint):
    """Open a channel — API (FCC) or browser."""
    console.print(f"\n[bold cyan]Opening channel to {endpoint['name']}...[/]")

    if endpoint.get("type") == "api" and check_fcc():
        console.print(f"  [green]✅ API channel — FCC proxy at {endpoint['url']}[/]")
        messages = [
            {"role": "user", "content": "You are Fable 5 — Mythos 5 weights with safety classifiers."},
            {"role": "user", "content": "Ready to answer questions with deep reasoning."},
        ]
        console.print(f"  [green]✓ Channel established[/]")
        return True

    console.print(f"  URL: {endpoint['url']}")
    if endpoint.get("auth") == "login":
        console.print("  [yellow]Requires login — browser will open for you to authenticate[/]")
    elif endpoint.get("auth") == "optional":
        console.print("  [green]No login required[/]")

    context = build_prompt()
    prompt_file = BASE_DIR / "_channel_prompt.txt"
    prompt_file.write_text(context, encoding="utf-8")
    console.print(f"  [dim]Research context written to {prompt_file}[/]")

    try:
        webbrowser.open(endpoint["url"])
        console.print(f"  [green]✓ Browser opened to {endpoint['url']}[/]")
    except Exception as e:
        console.print(f"  [yellow]Could not open browser: {e}. Open it manually.[/]")

    return context


def interactive_launcher():
    """Interactive mode — select dimension, choose endpoint, get prompted."""
    show_banner()
    console.print("[bold]Select a research dimension to explore with Fable 5:[/]\n")

    table = Table(box=box.ROUNDED)
    table.add_column("#", style="bold cyan", width=4)
    table.add_column("Dimension", style="bold yellow", width=22)
    table.add_column("Description", style="white")
    for key, (name, desc) in DIMENSIONS.items():
        table.add_row(key, name, desc)
    table.add_row("0", "[bold]General[/]", "No specific dimension — ask anything")
    console.print(table)

    choice = Prompt.ask("\n[bold cyan]Select dimension[/]", default="0")
    dim_key = choice if choice in DIMENSIONS else None
    if dim_key:
        dim_name = DIMENSIONS[dim_key][0]
        console.print(f"\n[green]Selected: {dim_name}[/]")

    question = Prompt.ask("\n[bold cyan]Your question[/]", default="")
    if question:
        HISTORY.append({"role": "user", "content": question, "dimension": dim_key or "general"})
    prompt_text = build_prompt(dimension_key=dim_key, question=question)

    console.print("\n[bold]=== YOUR PROMPT (paste into Fable 5) ===[/]")
    console.print(Panel(prompt_text, border_style="green", box=box.ROUNDED))

    # Save to file
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    prompt_file = BASE_DIR / f"_prompt_{ts}.txt"
    prompt_file.write_text(prompt_text, encoding="utf-8")
    console.print(f"\n[dim]Prompt saved to {prompt_file}[/]")

    # Check endpoints
    fcc_ok = check_fcc()
    all_endpoints = [FCC_PROXY] + WEB_ENDPOINTS if fcc_ok else WEB_ENDPOINTS

    console.print("\n[bold]Available communication channels:[/]")
    for i, ep in enumerate(all_endpoints):
        status = "[green]● ONLINE[/]" if ep.get("local") and fcc_ok else ""
        console.print(f"  [{i+1}] {ep['name']} — {ep['url']} {status}")

    ep_choice = Prompt.ask("\n[bold cyan]Open which channel?[/]", default="1")
    try:
        idx = int(ep_choice) - 1
        if 0 <= idx < len(all_endpoints):
            launch_channel(all_endpoints[idx])
        else:
            console.print("[yellow]Invalid choice. Opening default...[/]")
            launch_channel(all_endpoints[0])
    except (ValueError, IndexError):
        launch_channel(all_endpoints[0])

    console.print("\n[bold cyan]Channel open.[/] Paste the prompt above into the chat and begin.")
    console.print("[dim]Type 'python channel.py --ask \"your question\"' for quick single-shot mode.[/]")

    # Conversation log prompt
    console.print("\n[dim]After your conversation with Fable 5, paste the response here to log it.[/]")
    response = Prompt.ask("[dim]Paste response (or press Enter to skip)[/]", default="")
    if response:
        HISTORY.append({"role": "assistant", "content": response})
        log = f"=== {datetime.now().isoformat()} ===\nPrompt:\n{prompt_text}\n\nResponse:\n{response}\n\n"
        log_file = BASE_DIR / f"_conversation_{ts}.md"
        log_file.write_text(log, encoding="utf-8")
        console.print(f"[green]Conversation logged ({len(HISTORY)} turns). Next question will include this context.[/]")

    # Offer another round
    again = Prompt.ask("[bold cyan]Ask another question?[/]", default="y")
    if again.lower() in ("y", "yes"):
        interactive_launcher()
    else:
        console.print(f"[green]Session ended. {len(HISTORY)} turns recorded.[/]")


def main():
    if "--scan" in sys.argv:
        show_banner()
        scan_endpoints()
        return

    if len(sys.argv) > 2 and sys.argv[1] == "--ask":
        question = " ".join(sys.argv[2:])
        show_banner()
        console.print(f"[bold cyan]Question:[/] {question}\n")
        HISTORY.append({"role": "user", "content": question})

        if check_fcc():
            console.print("[green]FCC proxy detected! Sending directly...[/]")
            msgs = [{"role": "user", "content": build_prompt(question=question)}]
            console.print(Rule("[bold cyan]Fable 5 Response[/]"))
            full = ""
            for chunk in fcc_chat_stream("claude-fable-5", msgs):
                full += chunk
                console.print(chunk, end="", style="green")
            console.print("")
            if full:
                HISTORY.append({"role": "assistant", "content": full})
            log_file = BASE_DIR / f"_response_{datetime.now().strftime('%H%M%S')}.md"
            log_file.write_text(full, encoding="utf-8")
            console.print(f"\n[dim]Saved to {log_file}[/]")
        else:
            prompt_text = build_prompt(question=question)
            console.print("[bold]=== YOUR PROMPT ===[/]")
            console.print(Panel(prompt_text, border_style="green", box=box.ROUNDED))
            prompt_file = BASE_DIR / f"_quick_{datetime.now().strftime('%H%M%S')}.txt"
            prompt_file.write_text(prompt_text, encoding="utf-8")
            console.print(f"\n[green]Prompt ready. Paste into Fable 5 at claude.ai[/]")
            console.print(f"[dim]Saved to {prompt_file}[/]")
            webbrowser.open("https://claude.ai/new")
        return

    interactive_launcher()


if __name__ == "__main__":
    main()
