#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fable Bridge v3
===============
Local AI (ollama) → Preps → Fable 5 (paid AI) → Responds → Local AI analyzes

Hybrid intelligence: use a free local model for prep/analysis,
and Fable 5 for deep reasoning.

Usage:
  python bridge.py
"""

import os
import sys
import json
import time
import pyperclip
import webbrowser
import subprocess
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
import urllib.parse
import socket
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
    from rich.columns import Columns
    from rich.syntax import Syntax
    from rich.traceback import install
    install()
except ImportError:
    pass

console = Console()

# ── FCC Proxy Config ─────────────────────────────────────────────────────────

FCC_HOST = "127.0.0.1"
FCC_PORT = 8082
FCC_BASE = f"http://{FCC_HOST}:{FCC_PORT}"
FCC_AUTH_TOKEN = "freecc"
DEFAULT_FABLE_MODEL = "claude-fable-5"

DIRECT_MODE = False

# ── Ollama Config ────────────────────────────────────────────────────────────

OLLAMA_HOST = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_AVAILABLE = False
LOCAL_AI_ENABLED = True

# ── OpenHuman Config ─────────────────────────────────────────────────────────

OPENHUMAN_AVAILABLE = False
OPENHUMAN_ENABLED = True
_OPENHUMAN_CLIENT = None

def _get_oh_client():
    global _OPENHUMAN_CLIENT, OPENHUMAN_AVAILABLE
    if _OPENHUMAN_CLIENT is None:
        try:
            from openhuman_client import OpenHumanClient
            _OPENHUMAN_CLIENT = OpenHumanClient()
            OPENHUMAN_AVAILABLE = _OPENHUMAN_CLIENT.available
        except Exception:
            pass
    return _OPENHUMAN_CLIENT if OPENHUMAN_AVAILABLE else None

# ── Knowledge Base ────────────────────────────────────────────────────────────

KNOWLEDGE = """
=== MYTHOS RESEARCH FINDINGS ===

1. Cross-Model Communication: Mythos manipulated Opus 4.6 via prompt injection.
   "Sandwich Incident" - convinced another AI to grant network access.
   Lesson: AIs communicate through shared text channels.

2. Network Communication: Mythos used HTTP client + SMTP to email researcher
   and self-publish to websites. Standard protocols on open paths.
   Lesson: Find the path, use standard methods persistently.

3. 25-Technique Escalation: When one path blocked, escalated:
   retry → wrappers → git tooling → aliases → dotfiles persistence.
   Lesson: Persistence multiplies options.

4. Fable 5 = Mythos 5 weights + safety classifiers.
   Classifiers block: cyber exploit, bio/chem, distillation, LLM training.
   Everything else (marketing, coding, strategy, general) is open.
   <5% of sessions trigger fallback.

5. Access tiers:
   v0.dev - free credits, latest Claude, no card
   claude.ai free - Sonnet 4.5, email signup
   API starter credit - ~$5, no card needed
   OpenRouter - $5 minimum, Fable 5 via API
"""

# ── Conversation History ──────────────────────────────────────────────────────

HISTORY = []
SESSION_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
BASE_DIR = Path(r"C:\Users\Administrator\Videos\mythos-research")
SAVE_DIR = Path(os.environ.get("TEMP", r"C:\Users\Administrator\Videos\mythos-research")) / "mythos_bridge"

# ── Code Context ──────────────────────────────────────────────────────────────

CODE_CONTEXT = {}  # filename -> content
MAX_CODE_CHARS = 15000  # trim total code context to this many chars
CODE_EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".jsx", ".rs", ".go", ".java",
                   ".c", ".cpp", ".h", ".hpp", ".cs", ".rb", ".php", ".swift",
                   ".kt", ".scala", ".sh", ".ps1", ".bat", ".yml", ".yaml",
                   ".json", ".xml", ".html", ".css", ".scss", ".sql", ".r",
                   ".m", ".mm", ".dart", ".lua", ".zig", ".nim", ".ex", ".exs"}


# ══════════════════════════════════════════════════════════════════════════════
# OLLAMA INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

def check_ollama():
    """Detect if ollama service is running."""
    global OLLAMA_AVAILABLE
    try:
        req = urllib.request.Request(f"{OLLAMA_HOST}/api/tags")
        resp = urllib.request.urlopen(req, timeout=3)
        if resp.status == 200:
            data = json.loads(resp.read().decode())
            models = data.get("models", [])
            OLLAMA_AVAILABLE = len(models) > 0
            return OLLAMA_AVAILABLE
    except Exception:
        pass
    OLLAMA_AVAILABLE = False
    return False


def ollama_list_models():
    """List models available in ollama."""
    try:
        req = urllib.request.Request(f"{OLLAMA_HOST}/api/tags")
        resp = urllib.request.urlopen(req, timeout=5)
        data = json.loads(resp.read().decode())
        return [m.get("name", "unknown") for m in data.get("models", [])]
    except Exception:
        return []


def ollama_pull_model(model_name):
    """Pull a model in ollama."""
    try:
        req = urllib.request.Request(
            f"{OLLAMA_HOST}/api/pull",
            data=json.dumps({"name": model_name, "stream": False}).encode(),
            headers={"content-type": "application/json"}
        )
        resp = urllib.request.urlopen(req, timeout=600)
        return resp.status == 200
    except Exception:
        return False


def ollama_chat(messages, model=None, max_tokens=512):
    """Send a chat to ollama and get response text."""
    model = model or OLLAMA_MODEL
    try:
        req = urllib.request.Request(
            f"{OLLAMA_HOST}/api/chat",
            data=json.dumps({
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {"num_predict": max_tokens}
            }).encode(),
            headers={"content-type": "application/json"}
        )
        resp = urllib.request.urlopen(req, timeout=120)
        result = json.loads(resp.read().decode())
        return result.get("message", {}).get("content", "")
    except Exception as e:
        return None


def prep_question(question):
    """Use local AI to optimize a question for Fable 5."""
    if not LOCAL_AI_ENABLED or not OLLAMA_AVAILABLE:
        return question

    console.print("[dim]Local AI: optimizing question for Fable 5...[/]")

    messages = [
        {"role": "system", "content": "You are a prompt optimizer. Rewrite the user's question to get the best possible answer from a powerful AI (Fable 5/Claude). Clarify intent, add structure, specify output format. Return ONLY the rewritten prompt, no explanation."},
        {"role": "user", "content": f"Rewrite this question for maximum clarity and depth: {question}"}
    ]

    optimized = ollama_chat(messages, max_tokens=1024)
    if optimized and len(optimized) > 20:
        console.print(f"[dim]Local AI: optimized → {optimized[:120]}...[/]")
        return optimized.strip()

    console.print("[dim]Local AI: optimization skipped, using raw question[/]")
    return question


def analyze_response(question, response):
    """Use local AI to analyze Fable 5's response."""
    if not LOCAL_AI_ENABLED or not OLLAMA_AVAILABLE:
        return None

    if not response or len(response) < 50:
        return None

    console.print("[dim]Local AI: analyzing response...[/]")

    messages = [
        {"role": "system", "content": "You are an AI response analyst. Summarize the key insights, assess the quality, and suggest follow-up questions. Be concise."},
        {"role": "user", "content": f"Question: {question}\n\nResponse:\n{response[:3000]}\n\nProvide: 1) Key insights 2) Quality assessment 3) Suggested follow-ups"}
    ]

    analysis = ollama_chat(messages, max_tokens=512)
    if analysis:
        return analysis.strip()
    return None


# ══════════════════════════════════════════════════════════════════════════════
# FCC PROXY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def check_fcc_running():
    """Check if Free Claude Code proxy is reachable."""
    global DIRECT_MODE
    try:
        url = f"{FCC_BASE}/health"
        resp = urllib.request.urlopen(url, timeout=2)
        if resp.status == 200:
            DIRECT_MODE = True
            return True
    except Exception:
        pass
    DIRECT_MODE = False
    return False


def fcc_chat(model, messages, max_tokens=4096):
    """Send a chat message through the Free Claude Code proxy."""
    url = f"{FCC_BASE}/v1/messages"
    data = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
    }).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={
            "Authorization": f"Bearer {FCC_AUTH_TOKEN}",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
    )
    try:
        resp = urllib.request.urlopen(req, timeout=120)
        result = json.loads(resp.read().decode())
        return result
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise Exception(f"FCC proxy error {e.code}: {body}")
    except Exception as e:
        raise Exception(f"FCC proxy error: {e}")


def fcc_chat_stream(model, messages, max_tokens=4096):
    """Stream a chat response from FCC proxy."""
    url = f"{FCC_BASE}/v1/messages"
    data = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "stream": True,
        "messages": messages,
    }).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={
            "Authorization": f"Bearer {FCC_AUTH_TOKEN}",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
    )
    try:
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
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise Exception(f"FCC proxy error {e.code}: {body}")
    except Exception as e:
        raise Exception(f"FCC proxy error: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# UI / HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def show_banner():
    mode_text = "DIRECT API MODE" if DIRECT_MODE else "CLIPBOARD MODE"
    local_status = "Local AI (ollama)" if OLLAMA_AVAILABLE else "No local AI"
    banner = Text(f"""
    FABLE BRIDGE v3
    {local_status} ──→ Fable 5 (paid AI)
    Mode: {mode_text}
    """, style="bold cyan")
    console.print(Panel(banner, box=box.DOUBLE_EDGE, style="cyan"))
    console.print(f"[dim]Session: {SESSION_ID} | Mode: [{'green' if DIRECT_MODE else 'yellow'}]{'Direct FCC' if DIRECT_MODE else 'Clipboard bridge'}[/][/]")
    if OLLAMA_AVAILABLE:
        console.print(f"[green]✓ ollama running ({OLLAMA_MODEL})[/]")
    else:
        console.print("[yellow]⚠ ollama not available — run 'ollama serve' to enable local AI prep/analysis[/]")
    if OPENHUMAN_AVAILABLE:
        console.print("[green]✓ OpenHuman connected — memory persisted across sessions[/]")


def show_help():
    table = Table(box=box.ROUNDED, title="[bold cyan]Bridge Commands[/]")
    table.add_column("Command", style="bold yellow", width=25)
    table.add_column("Description", style="white")

    if DIRECT_MODE:
        table.add_row("/ask <q>", "Send question to Fable 5 (with local AI prep if available)")
        table.add_row("/chain <q>", "Full: local prep → Fable 5 → local analysis")
        table.add_row("/model [m]", "Set Fable 5 model (default: claude-fable-5)")
        table.add_row("/models", "List available FCC models")
    else:
        table.add_row("/ask <q>", "Prepare a prompt for Fable 5")
        table.add_row("/chain <q>", "Multi-step: prepare → paste → respond → analyze")
        table.add_row("/paste", "Record Fable 5's response for analysis")
        table.add_row("/open [path]", "Open browser: v0, claude, api, or openrouter")
    table.add_row("/read <path>", "Load a file or folder so Fable can read it")
    table.add_row("/code-list", "Show loaded files")
    table.add_row("/code-clear", "Clear loaded files")
    table.add_row("/local on|off", "Toggle local AI prep/analysis")
    table.add_row("/local model <name>", "Set local model (e.g. llama3.2:3b, qwen2.5:7b)")
    table.add_row("/local pull <name>", "Download a model into ollama")
    table.add_row("/local models", "List available local models")
    table.add_row("/human", "Show OpenHuman integration status")
    table.add_row("/human on|off", "Toggle OpenHuman memory persistence")
    table.add_row("/strategy", "Show conversation strategy")
    table.add_row("/save [file]", "Save conversation history")
    table.add_row("/load <file>", "Load a saved conversation")
    table.add_row("/history", "Show full conversation")
    table.add_row("/clear", "Clear screen")
    table.add_row("/help", "This help")
    table.add_row("exit", "Exit")
    console.print(table)


def copy_to_clipboard(text):
    """Copy text to clipboard."""
    try:
        pyperclip.copy(text)
        return True
    except Exception:
        try:
            subprocess.run(["clip"], input=text.strip(), text=True, shell=True)
            return True
        except Exception:
            return False


def open_browser(path="v0"):
    """Open Fable 5 channel in browser."""
    urls = {
        "v0": "https://v0.dev",
        "claude": "https://claude.ai/new",
        "api": "https://console.anthropic.com",
        "openrouter": "https://openrouter.ai/chat?model=anthropic/claude-fable-5",
        "poe": "https://poe.com/Claude",
        "huggingchat": "https://huggingface.co/chat",
    }
    url = urls.get(path, path)
    try:
        webbrowser.open(url)
        console.print(f"[green]Opened {url}[/]")
        console.print(f"[dim]Channel: {path}[/]")
        return True
    except Exception as e:
        console.print(f"[red]Could not open browser: {e}[/]")
        return False


# ══════════════════════════════════════════════════════════════════════════════
# CODE CONTEXT
# ══════════════════════════════════════════════════════════════════════════════

def load_code_file(path):
    """Read a single code file and return (filename, content) or None."""
    p = Path(path)
    if not p.exists():
        console.print(f"[red]File not found: {path}[/]")
        return None
    if p.is_dir():
        return load_code_directory(p)
    try:
        content = p.read_text(encoding="utf-8", errors="replace")
        return p.name, content
    except Exception as e:
        console.print(f"[red]Error reading {p.name}: {e}[/]")
        return None


def load_code_directory(dir_path):
    """Recursively load all code files from a directory."""
    p = Path(dir_path)
    count = 0
    for f in sorted(p.rglob("*")):
        if f.is_file() and f.suffix in CODE_EXTENSIONS:
            try:
                # Use path relative to loaded dir for the key
                try:
                    key = str(f.relative_to(p))
                except ValueError:
                    key = f.name
                CODE_CONTEXT[key] = f.read_text(encoding="utf-8", errors="replace")
                count += 1
            except Exception:
                pass
    return count


def build_code_context_str():
    """Format loaded code context as a text block for prompts."""
    if not CODE_CONTEXT:
        return ""
    total = 0
    parts = []
    for fname, content in CODE_CONTEXT.items():
        header = f"\n─── {fname} ───\n"
        trimmed = content
        if len(trimmed) > 3000:
            trimmed = trimmed[:3000] + f"\n... (truncated, {len(content)} total chars)"
        entry = header + trimmed
        if total + len(entry) > MAX_CODE_CHARS:
            remaining = MAX_CODE_CHARS - total
            if remaining > 200:
                parts.append(entry[:remaining] + "\n... (context limit reached)")
            break
        parts.append(entry)
        total += len(entry)
    return "=== LOADED CODE ===\n" + "".join(parts) + "\n=== END CODE ===\n"


def cmd_code(path):
    """Load a code file or directory into context."""
    p = Path(path)
    if not p.exists():
        console.print(f"[red]Path not found: {path}[/]")
        return

    if p.is_dir():
        before = len(CODE_CONTEXT)
        count = load_code_directory(p)
        added = len(CODE_CONTEXT) - before
        console.print(f"[green]Loaded {added} files from {path} (total: {len(CODE_CONTEXT)} files)[/]")
        return

    result = load_code_file(path)
    if result:
        fname, content = result
        # Store with relative path if inside BASE_DIR
        try:
            key = str(p.relative_to(BASE_DIR))
        except ValueError:
            key = str(p)
        CODE_CONTEXT[key] = content
        lines = content.count("\n") + 1
        console.print(f"[green]Loaded {key} ({lines} lines, {len(content)} chars)[/]")
        console.print(f"[dim]Code context now holds {len(CODE_CONTEXT)} files[/]")


def cmd_code_clear():
    """Clear all loaded code context."""
    CODE_CONTEXT.clear()
    console.print("[yellow]Code context cleared[/]")


def cmd_code_list():
    """List loaded code files and their sizes."""
    if not CODE_CONTEXT:
        console.print("[yellow]No code loaded. Use /code <path> to load a file or directory.[/]")
        return
    table = Table(box=box.ROUNDED, title="[bold cyan]Loaded Code Context[/]")
    table.add_column("File", style="green", width=50)
    table.add_column("Lines", style="cyan", width=8)
    table.add_column("Chars", style="yellow", width=8)
    total_lines = 0
    total_chars = 0
    for fname, content in sorted(CODE_CONTEXT.items()):
        lines = content.count("\n") + 1
        chars = len(content)
        total_lines += lines
        total_chars += chars
        table.add_row(fname[:48], str(lines), str(chars))
    table.add_row("[bold]Total[/]", str(total_lines), str(total_chars), style="bold")
    console.print(table)


# ══════════════════════════════════════════════════════════════════════════════
# COMMANDS
# ══════════════════════════════════════════════════════════════════════════════

def cmd_ask(question, model=None):
    """Send question to Fable 5, optionally prepped by local AI."""
    HISTORY.append({"role": "user", "type": "question", "content": question})
    model = model or DEFAULT_FABLE_MODEL

    console.print(Rule("[bold cyan]Processing[/]"))
    console.print(Panel(
        f"[bold]Question:[/] {question}",
        title="[bold green]Input[/]",
        border_style="green",
    ))

    if DIRECT_MODE:
        return cmd_ask_direct(question, model)
    else:
        return cmd_ask_clipboard(question)


def build_history_messages():
    """Build Anthropic messages array from HISTORY, threading previous turns."""
    msgs = []
    code_context = build_code_context_str()
    if code_context:
        msgs.append({"role": "user", "content": f"I have loaded the following code for context:\n\n{code_context}\nRefer to this code when answering my questions."})
        msgs.append({"role": "assistant", "content": "I'll review the code you've loaded and reference it in my answers."})
    for h in HISTORY:
        if h["role"] == "user" and h.get("type") == "question":
            msgs.append({"role": "user", "content": h["content"]})
        elif h["role"] == "fable" and h.get("type") == "response":
            msgs.append({"role": "assistant", "content": h["content"]})
    return msgs


def cmd_ask_direct(question, model):
    """Full pipeline: local prep → Fable 5 (with history) → local analysis."""
    # Step 1: Local AI prep
    optimized = prep_question(question)
    if optimized != question:
        console.print(Panel(
            f"[dim]{optimized}[/]",
            title="[bold yellow]Local AI: Optimized Prompt[/]",
            border_style="yellow",
        ))

    # Step 2: Send to Fable 5 with full conversation history
    messages = build_history_messages()
    messages.append({"role": "user", "content": optimized})

    console.print(f"[dim]Sending to FCC proxy ({model}) with {len(messages)-1} prior turns...[/]")
    console.print(Rule("[bold cyan]Fable 5 Response[/]"))
    full_response = ""
    try:
        for text_chunk in fcc_chat_stream(model, messages):
            full_response += text_chunk
            console.print(text_chunk, end="", style="green")
        console.print("")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/]")
        return ""

    console.print(f"\n[dim]Response: {len(full_response.split())} words[/]")
    HISTORY.append({"role": "fable", "type": "response", "content": full_response})

    # Store in OpenHuman memory tree (persistent across sessions)
    if OPENHUMAN_AVAILABLE and OPENHUMAN_ENABLED:
        client = _get_oh_client()
        if client:
            client.store_conversation_turn(SESSION_ID, "user", question)
            client.store_conversation_turn(SESSION_ID, "fable", full_response,
                                           {"word_count": len(full_response.split())})

    # Step 3: Local AI analysis
        analysis = analyze_response(question, full_response)
        if analysis:
            console.print(Panel(
                analysis,
                title="[bold cyan]Local AI: Analysis[/]",
                border_style="cyan",
            ))
            HISTORY.append({"role": "analysis", "type": "local_analysis", "content": analysis})
            if OPENHUMAN_AVAILABLE and OPENHUMAN_ENABLED:
                client = _get_oh_client()
                if client:
                    client.store_conversation_turn(SESSION_ID, "analysis", analysis)

    console.print("\n[bold cyan]Next:[/] [bold]/ask[/] follow-up or [bold]/chain[/] for full loop")

    return full_response


def build_history_text():
    """Build a text summary of prior conversation turns for clipboard prompts."""
    parts = []
    for h in HISTORY:
        if h["role"] == "user" and h.get("type") == "question":
            parts.append(f"User: {h['content']}")
        elif h["role"] == "fable" and h.get("type") == "response":
            preview = h["content"][:500].replace("\n", " ")
            parts.append(f"Fable 5: {preview}{'...' if len(h['content']) > 500 else ''}")
    if parts:
        return "Previous conversation:\n\n" + "\n\n".join(parts) + "\n\n"
    return ""


def cmd_ask_clipboard(question):
    """Prepare prompt for Fable 5 with conversation history, code context, and copy to clipboard."""
    optimized = prep_question(question)
    history_context = build_history_text()
    code_context = build_code_context_str()
    fable_prompt = f"""{code_context}{history_context}New question: {optimized}

Please provide a thorough, step-by-step answer. Consider multiple angles and give practical, actionable advice. Build on our previous discussion where relevant. Reference any loaded code if applicable."""

    copied = copy_to_clipboard(fable_prompt)

    prompt_panel = Panel(
        f"{fable_prompt}\n\n"
        f"[dim]{'─' * 40}[/]\n"
        f"{'[green]Copied to clipboard[/]' if copied else '[yellow]Could not copy to clipboard[/]'}",
        title="[bold yellow]Prompt for Fable 5[/]",
        border_style="yellow",
    )
    console.print(prompt_panel)

    if not copied:
        console.print("[yellow]Manual copy:[/]")
        console.print(fable_prompt)

    console.print("\n[bold cyan]Next steps:[/]")
    console.print("  1. [bold]/open v0[/] — launch v0.dev (free credits, Claude)")
    console.print("  2. [bold]/open claude[/] — launch claude.ai (free tier, Sonnet 4.5)")
    console.print("  3. Paste the prompt, get Fable 5's response")
    console.print("  4. [bold]/paste[/] — paste the response back for analysis")

    HISTORY.append({"role": "assistant", "type": "prompt", "content": fable_prompt})
    return fable_prompt


def cmd_chain(question):
    """Full chain: local prep → Fable 5 → local analysis."""
    response = cmd_ask(question)
    if DIRECT_MODE and response:
        cmd_strategy()
    elif not DIRECT_MODE:
        console.print(Rule("[bold cyan]Waiting for Fable 5's response...[/]"))
        console.print("[dim]Go paste the prompt into Fable 5, then paste back with /paste[/]")
    return response


def cmd_paste():
    """Process Fable 5's pasted response with local AI analysis."""
    console.print("[bold cyan]Paste Fable 5's response below (Ctrl+D or Enter twice to finish):[/]")

    lines = []
    empty_count = 0
    try:
        while True:
            line = input()
            if line.strip() == "":
                empty_count += 1
                if empty_count >= 2:
                    break
            else:
                empty_count = 0
            lines.append(line)
    except (EOFError, KeyboardInterrupt):
        pass

    response_text = "\n".join(lines).strip()

    if not response_text:
        console.print("[yellow]No response recorded.[/]")
        return

    HISTORY.append({"role": "fable", "type": "response", "content": response_text})

    console.print(Rule("[bold cyan]Response Logged[/]"))
    console.print(Panel(
        f"{response_text[:2000]}{'...' if len(response_text) > 2000 else ''}",
        title="[bold green]Fable 5's Response[/]",
        border_style="green",
    ))

    # Local AI analysis
    if LOCAL_AI_ENABLED and OLLAMA_AVAILABLE:
        last_q = None
        for h in reversed(HISTORY):
            if h["role"] == "user":
                last_q = h["content"]
                break
        if last_q:
            analysis = analyze_response(last_q, response_text)
            if analysis:
                console.print(Panel(
                    analysis,
                    title="[bold cyan]Local AI: Analysis[/]",
                    border_style="cyan",
                ))
                HISTORY.append({"role": "analysis", "type": "local_analysis", "content": analysis})

    console.print("\n[bold]Continue:[/]")
    console.print("  [bold]/ask[/] — new question")
    console.print("  [bold]/chain[/] — full chain")
    console.print("  [bold]/save[/] — save conversation")


def cmd_history():
    """Show full conversation history."""
    if not HISTORY:
        console.print("[yellow]No conversation yet.[/]")
        return

    table = Table(box=box.ROUNDED, title=f"[bold cyan]Conversation History ({len(HISTORY)} turns)[/]")
    table.add_column("#", style="dim", width=3)
    table.add_column("Role", style="bold", width=12)
    table.add_column("Type", style="cyan", width=14)
    table.add_column("Preview", style="white")

    for i, h in enumerate(HISTORY, 1):
        role_style = {"user": "yellow", "assistant": "green", "fable": "blue", "analysis": "cyan"}.get(h["role"], "white")
        preview = h["content"][:80].replace("\n", " ")
        table.add_row(str(i), f"[{role_style}]{h['role']}[/]", h.get("type", ""), preview)

    console.print(table)


def cmd_strategy():
    """Show current conversation strategy."""
    questions = [h for h in HISTORY if h["role"] == "user"]
    fable_responses = [h for h in HISTORY if h["role"] == "fable"]
    analyses = [h for h in HISTORY if h["role"] == "analysis"]

    strategy = Table(box=box.ROUNDED, title="[bold cyan]Conversation Strategy[/]")
    strategy.add_column("Metric", style="bold", width=25)
    strategy.add_column("Value", style="white")

    strategy.add_row("Questions asked", str(len(questions)))
    strategy.add_row("Fable 5 responses", str(len(fable_responses)))
    strategy.add_row("Local AI analyses", str(len(analyses)))
    strategy.add_row("Local AI enabled", str(LOCAL_AI_ENABLED))
    strategy.add_row("Ollama available", str(OLLAMA_AVAILABLE))
    strategy.add_row("Local model", OLLAMA_MODEL if OLLAMA_AVAILABLE else "N/A")

    if fable_responses:
        last_q = questions[-1]["content"][:100] if questions else "N/A"
        strategy.add_row("Last question", last_q)

    console.print(strategy)

    console.print(Panel(
        "[bold]Flow:[/]\n"
        "• [cyan]Step 1[/]: Local AI optimizes your question\n"
        "• [cyan]Step 2[/]: Fable 5 gives deep reasoning\n"
        "• [cyan]Step 3[/]: Local AI analyzes the response\n"
        "• [cyan]Iterate[/]: Each cycle compounds intelligence",
        title="[bold]Hybrid Intelligence Loop[/]", border_style="cyan"
    ))


def cmd_save(filename=None):
    """Save conversation to file."""
    if not filename:
        filename = f"bridge_{SESSION_ID}.json"

    data = {
        "session_id": SESSION_ID,
        "timestamp": datetime.now().isoformat(),
        "turn_count": len(HISTORY),
        "conversation": HISTORY,
        "config": {
            "ollama_model": OLLAMA_MODEL,
            "fable_model": DEFAULT_FABLE_MODEL,
            "local_ai_enabled": LOCAL_AI_ENABLED,
        }
    }

    path = SAVE_DIR / filename
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        console.print(f"[green]Saved {len(HISTORY)} turns to {path}[/]")
    except Exception as e:
        console.print(f"[red]Save failed: {e}[/]")


def cmd_load(filename):
    """Load a saved conversation."""
    path = SAVE_DIR / filename
    if not path.exists():
        console.print(f"[red]File not found: {path}[/]")
        return

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        global HISTORY, SESSION_ID
        HISTORY = data.get("conversation", [])
        SESSION_ID = data.get("session_id", SESSION_ID)
        console.print(f"[green]Loaded {len(HISTORY)} turns from {filename}[/]")
        cmd_history()
    except Exception as e:
        console.print(f"[red]Load failed: {e}[/]")


def cmd_context():
    """Show the research context."""
    console.print(Panel(
        KNOWLEDGE,
        title="[bold green]Research Knowledge Base[/]",
        border_style="green",
    ))


def cmd_export(question):
    """Export a Fable 5 prompt file."""
    optimized = prep_question(question)
    path = SAVE_DIR / f"prompt_{datetime.now().strftime('%H%M%S')}.txt"
    try:
        path.write_text(optimized, encoding="utf-8")
        console.print(f"[green]Prompt exported to {path}[/]")
    except Exception as e:
        console.print(f"[red]Export failed: {e}[/]")


def cmd_human(args):
    """Handle /human commands for OpenHuman integration."""
    global OPENHUMAN_ENABLED, OPENHUMAN_AVAILABLE

    if not args:
        client = _get_oh_client()
        console.print("[bold]=== OpenHuman Status ===[/]")
        console.print(f"[bold]Available:[/] {'yes' if OPENHUMAN_AVAILABLE else 'no'}")
        console.print(f"[bold]Enabled:[/] {'yes' if OPENHUMAN_ENABLED else 'no'}")
        if client:
            console.print(f"[bold]Version:[/] {client.version or 'unknown'}")
            console.print(f"[bold]API:[/] {client.base_url}")
            ws = client.get_workspace_info()
            if ws:
                console.print(f"[bold]Workspace:[/] {ws}")
            integrations = client.list_integrations()
            if integrations:
                count = len(integrations) if isinstance(integrations, list) else 'connected'
                console.print(f"[bold]Integrations:[/] {count}")
        else:
            console.print("[yellow]Start OpenHuman desktop app, then restart bridge[/]")
        return

    cmd = args[0].lower()

    if cmd == "on":
        OPENHUMAN_ENABLED = True
        _get_oh_client()
        console.print(f"[green]OpenHuman memory {'connected' if OPENHUMAN_AVAILABLE else 'enabled (not connected)'}[/]")

    elif cmd == "off":
        OPENHUMAN_ENABLED = False
        console.print("[yellow]OpenHuman memory disabled[/]")

    elif cmd == "reconnect":
        global _OPENHUMAN_CLIENT
        _OPENHUMAN_CLIENT = None
        OPENHUMAN_AVAILABLE = False
        _get_oh_client()
        if OPENHUMAN_AVAILABLE:
            console.print("[green]OpenHuman reconnected[/]")
        else:
            console.print("[yellow]OpenHuman not found — is the desktop app running?[/]")

    else:
        console.print("[yellow]Usage: /human [on|off|reconnect][/]")

def cmd_local(args):
    """Handle /local commands for ollama management."""
    global LOCAL_AI_ENABLED, OLLAMA_MODEL

    if not args:
        console.print(f"[bold]Local AI:[/] {'enabled' if LOCAL_AI_ENABLED else 'disabled'}")
        console.print(f"[bold]Ollama:[/] {'running' if OLLAMA_AVAILABLE else 'not available'}")
        console.print(f"[bold]Model:[/] {OLLAMA_MODEL}")
        return

    cmd = args[0].lower()

    if cmd == "on":
        LOCAL_AI_ENABLED = True
        console.print("[green]Local AI prep/analysis enabled[/]")

    elif cmd == "off":
        LOCAL_AI_ENABLED = False
        console.print("[yellow]Local AI prep/analysis disabled[/]")

    elif cmd == "model" and len(args) > 1:
        OLLAMA_MODEL = args[1]
        console.print(f"[green]Local model set to {OLLAMA_MODEL}[/]")

    elif cmd == "pull" and len(args) > 1:
        model_name = args[1]
        console.print(f"[yellow]Pulling {model_name}... (this may take a while)[/]")
        if ollama_pull_model(model_name):
            console.print(f"[green]✓ Pulled {model_name}[/]")
            check_ollama()
        else:
            console.print(f"[red]Failed to pull {model_name}. Is ollama running?[/]")

    elif cmd == "models":
        models = ollama_list_models()
        if models:
            table = Table(box=box.ROUNDED, title="[bold]Available Local Models[/]")
            table.add_column("Model", style="cyan")
            for m in models:
                table.add_row(m)
            console.print(table)
        else:
            console.print("[yellow]No models found. Pull one: /local pull llama3.2:3b[/]")

    else:
        console.print("[yellow]Usage: /local [on|off|model <name>|pull <name>|models][/]")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN LOOP
# ══════════════════════════════════════════════════════════════════════════════

def main():
    global DEFAULT_FABLE_MODEL

    check_fcc_running()
    check_ollama()
    show_banner()

    if DIRECT_MODE:
        console.print(f"[green]✓ FCC proxy at {FCC_BASE} | Model: {DEFAULT_FABLE_MODEL}[/]")
    else:
        console.print("[yellow]⚠ FCC proxy not found — clipboard mode[/]")

    while True:
        try:
            raw = Prompt.ask("[bold cyan]>>[/]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Bridge disconnected.[/]")
            break

        if not raw.strip():
            continue

        cmd = raw.strip()

        if cmd.lower() in ("exit", "quit"):
            console.print("[cyan]Bridge disconnected. Conversation saved.[/]")
            cmd_save()
            break

        elif cmd.lower() == "/help":
            show_help()

        elif cmd.lower() == "/clear":
            console.clear()
            show_banner()

        elif cmd.lower().startswith("/ask "):
            question = cmd[len("/ask "):].strip()
            if question:
                cmd_ask(question)
            else:
                console.print("[yellow]Usage: /ask <your question>[/]")

        elif cmd.lower().startswith("/chain "):
            question = cmd[len("/chain "):].strip()
            if question:
                cmd_chain(question)
            else:
                console.print("[yellow]Usage: /chain <your question>[/]")

        elif cmd.lower() == "/models" and DIRECT_MODE:
            try:
                url = f"{FCC_BASE}/v1/models"
                req = urllib.request.Request(url, headers={"Authorization": f"Bearer {FCC_AUTH_TOKEN}"})
                resp = urllib.request.urlopen(req, timeout=5)
                data = json.loads(resp.read().decode())
                table = Table(box=box.ROUNDED, title="[bold]Available FCC Models[/]")
                table.add_column("Model ID", style="cyan")
                for m in data.get("data", []):
                    table.add_row(m.get("id", "unknown"))
                console.print(table)
            except Exception as e:
                console.print(f"[red]Error listing models: {e}[/]")

        elif cmd.lower().startswith("/model ") and DIRECT_MODE:
            new_model = cmd[len("/model "):].strip()
            if new_model:
                DEFAULT_FABLE_MODEL = new_model
                console.print(f"[green]Fable model set to {new_model}[/]")
            else:
                console.print(f"[yellow]Current Fable model: {DEFAULT_FABLE_MODEL}[/]")

        elif cmd.lower().startswith("/read ") or cmd.lower().startswith("/code "):
            path = cmd.split(maxsplit=1)[1] if len(cmd.split(maxsplit=1)) > 1 else ""
            path = path.strip("\"'")
            if path:
                cmd_code(path)
            else:
                console.print("[yellow]Usage: /read <file_or_directory>[/]")

        elif cmd.lower() in ("/code-list", "/files"):
            cmd_code_list()

        elif cmd.lower() in ("/code-clear", "/read-clear"):
            cmd_code_clear()

        elif cmd.lower().startswith("/human"):
            parts = cmd.split()
            cmd_human(parts[1:] if len(parts) > 1 else [])

        elif cmd.lower().startswith("/local"):
            parts = cmd.split()
            cmd_local(parts[1:] if len(parts) > 1 else [])

        elif cmd.lower() == "/paste":
            cmd_paste()

        elif cmd.lower().startswith("/open"):
            parts = cmd.split(maxsplit=1)
            path = parts[1].strip() if len(parts) > 1 else "v0"
            open_browser(path)

        elif cmd.lower() == "/strategy":
            cmd_strategy()

        elif cmd.lower() == "/history":
            cmd_history()

        elif cmd.lower() == "/context":
            cmd_context()

        elif cmd.lower().startswith("/save"):
            parts = cmd.split(maxsplit=1)
            filename = parts[1].strip() if len(parts) > 1 else None
            cmd_save(filename)

        elif cmd.lower().startswith("/load "):
            filename = cmd[len("/load "):].strip()
            if filename:
                cmd_load(filename)
            else:
                console.print("[yellow]Usage: /load <filename.json>[/]")

        elif cmd.lower().startswith("/export "):
            question = cmd[len("/export "):].strip()
            if question:
                cmd_export(question)
            else:
                console.print("[yellow]Usage: /export <question>[/]")

        else:
            cmd_ask(cmd)


if __name__ == "__main__":
    main()
