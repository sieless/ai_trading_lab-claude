# ============================================
# AGI TRADING LAB ORCHESTRATOR - FINAL VERSION
# Runs all 6 agents together in one window
# ============================================

import subprocess
import threading
import json
import time
import os
import sqlite3
from datetime import datetime
from rich.console import Console
from state_manager import init_db, get_agent_heartbeats

console = Console()
processes = {}

def run_agent(name, script):
    try:
        process = subprocess.Popen(
            ["python", "-u", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        processes[name] = process
        return process
    except Exception as e:
        console.print(f"[red]Error starting {name}: {e}[/red]")
        return None

def stream_output(name, process, color):
    def read_stdout():
        try:
            for line in process.stdout:
                line = line.strip()
                if line:
                    console.print(f"[{color}][{name}][/{color}] {line}")
        except Exception:
            pass
            
    def read_stderr():
        try:
            for line in process.stderr:
                line = line.strip()
                if line:
                    console.print(f"[bold red][{name} ERR][/bold red] {line}")
        except Exception:
            pass

    threading.Thread(target=read_stdout, daemon=True).start()
    threading.Thread(target=read_stderr, daemon=True).start()

def read_chat_log():
    try:
        with open("chat_log.json", "r") as f:
            return json.load(f)
    except Exception:
        return []

def read_signal():
    try:
        with open("latest_signal.json", "r") as f:
            return json.load(f)
    except Exception:
        return None

def read_risk_decision():
    try:
        with open("risk_decision.json", "r") as f:
            return json.load(f)
    except Exception:
        return None

def read_market_data():
    try:
        with open("market_data.json", "r") as f:
            return json.load(f)
    except Exception:
        return None

def read_open_trades():
    try:
        with open("open_trades.json", "r") as f:
            return json.load(f)
    except Exception:
        return []

def read_trade_log():
    try:
        trades = []
        with open("logs/trades.log", "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    trades.append(json.loads(line))
        return trades[-5:]
    except Exception:
        return []

def read_news_data():
    try:
        with open("news_data.json", "r") as f:
            return json.load(f)
    except Exception:
        return None

def read_api_tracker():
    try:
        with open("api_tracker.json", "r") as f:
            data = json.load(f)
            if data.get("date") == datetime.now().strftime("%Y-%m-%d"):
                return data.get("tokens_saved", 0)
    except Exception:
        pass
    return 0

def generate_sparkline(profits):
    if not profits: return "No data"
    chars = " ▂▃▄▅▆▇█"
    min_p = min(profits)
    max_p = max(profits)
    if min_p == max_p: return chars[4] * len(profits)
    spark = ""
    for p in profits:
        idx = int((p - min_p) / (max_p - min_p) * 7)
        spark += chars[idx]
    return f"[{spark}]"

def read_profit_trajectory():
    try:
        conn = sqlite3.connect('agi_state.db')
        c = conn.cursor()
        c.execute("SELECT profit FROM trade_telemetry WHERE close_time IS NOT NULL ORDER BY id DESC LIMIT 15")
        rows = c.fetchall()
        conn.close()
        return [r[0] for r in reversed(rows)]
    except Exception:
        return []

def build_dashboard():
    lines = []
    lines.append("")
    lines.append("=" * 70)
    lines.append("         AGI MULTI-AGENT TRADING LAB - LIVE DASHBOARD")
    lines.append(f"         {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 70)

    # Agent Status (from processes)
    lines.append("")
    lines.append("[ AGENT STATUS ]")
    lines.append("-" * 70)
    agent_list = [
        ("DataAgent",          "data_agent.py"),
        ("NotificationAgent",  "notification_agent.py"),
        ("DerivAgent",         "deriv_agent.py"),
        ("NewsAgent",          "news_agent.py"),
        ("FearGreedAgent",     "fear_greed_agent.py"),
        ("SessionAgent",       "session_agent.py"),
        ("PerformanceTracker", "performance_tracker.py"),
        ("MetaEvaluationAgent","meta_evaluation_agent.py"),
        ("StrategyAgent",      "strategy_agent.py"),
        ("RiskAgent",          "risk_agent.py"),
        ("ExecutionAgent",     "execution_agent.py"),
        ("SupervisorAgent",    "supervisor_agent.py"),
    ]
    for name, script in agent_list:
        proc   = processes.get(name)
        status = "RUNNING" if (proc and proc.poll() is None) else "STOPPED"
        symbol = "[OK] " if status == "RUNNING" else "[!!] "
        lines.append(f"  {symbol} {name:<25} {status}")

# Session Panel
    lines.append("")
    lines.append("[ TRADING SESSION ]")
    lines.append("-" * 70)
    try:
        with open("session_data.json", "r") as f:
            sess = json.load(f)
        lines.append(
            f"  Session: {sess.get('session','N/A'):<20} "
            f"Mode: {sess.get('mode','N/A'):<20} "
            f"Nairobi: {sess.get('nairobi_time','N/A')}")
        lines.append(
            f"  Symbol:  {sess.get('primary_symbol','N/A'):<20} "
            f"Timeframe: {sess.get('timeframe','N/A'):<10} "
            f"Trade: {sess.get('good_to_trade', False)}")
        lines.append(
            f"  TP: {sess.get('tp_pips',0)} pips | "
            f"SL: {sess.get('sl_pips',0)} pips | "
            f"Min Conf: {sess.get('min_confidence',55)}% | "
            f"Lot x{sess.get('lot_multiplier',1.0)}")
        lines.append(f"  {sess.get('description','')}")
    except Exception:
        lines.append("  Waiting for session data...")

    # News Status
    lines.append("")
    lines.append("[ NEWS AND MARKET SENTIMENT ]")
    lines.append("-" * 70)
    news = read_news_data()
    if news:
        impact    = news.get("impact", {})
        sentiment = news.get("sentiment", {})
        headlines = news.get("headlines", [])
        lines.append(f"  Impact:      {impact.get('overall_impact','N/A')} | "
                     f"Safe to trade: {impact.get('safe_to_trade', True)}")
        lines.append(f"  Sentiment:   {sentiment.get('sentiment','N/A')} "
                     f"(score: {sentiment.get('score',50)}/100)")
        lines.append(f"  Reason:      {impact.get('reason','N/A')}")
        if headlines:
            lines.append(f"  Top headline: "
                         f"{headlines[0].get('title','')[:60]}")
    else:
        lines.append("  Waiting for news data...")

# Fear and Greed Panel
    lines.append("")
    lines.append("[ FEAR AND GREED INDEX ]")
    lines.append("-" * 70)
    try:
        with open("fear_greed_data.json", "r") as f:
            fg = json.load(f)
        fg_data  = fg.get("fear_greed", {})
        interp   = fg.get("interpretation", {})
        value    = fg_data.get("value", 50)
        label    = fg_data.get("label", "Neutral")
        filled   = int(value / 5)
        # Use safe ASCII characters to avoid Windows cp1252 UnicodeEncodeError
        bar      = "#" * filled + "-" * (20 - filled)
        lines.append(
            f"  [{bar}] {value}/100 - {label}")
        lines.append(
            f"  Sentiment:   {interp.get('sentiment', 'N/A')} | "
            f"Crypto Bias: {interp.get('crypto_bias', 'N/A')}")
        lines.append(
            f"  Risk Level:  {interp.get('risk_level', 'N/A')} | "
            f"Lot Adjust: {interp.get('lot_adjustment', 1.0)}x")
        lines.append(
            f"  Guidance:    {interp.get('guidance', 'N/A')}")
    except Exception:
        lines.append("  Waiting for Fear and Greed data...")

    # Live Prices
    lines.append("")
    lines.append("[ LIVE MARKET PRICES ]")
    lines.append("-" * 70)
    prices = read_market_data()
    if prices:
        for sym, data in prices.items():
            lines.append(
                f"  {sym:<10} "
                f"Bid: {data['bid']:<12} "
                f"Ask: {data['ask']:<12} "
                f"Updated: {data['time']}"
            )
    else:
        lines.append("  Waiting for market data...")

    # Latest Signal
    lines.append("")
    lines.append("[ LATEST AI SIGNAL ]")
    lines.append("-" * 70)
    signal = read_signal()
    if signal:
        lines.append(f"  Symbol:      {signal.get('symbol','N/A')}")
        lines.append(f"  Signal:      {signal.get('signal','N/A')}")
        lines.append(f"  Confidence:  {signal.get('confidence',0)}%")
        lines.append(f"  Entry:       {signal.get('entry','N/A')}")
        lines.append(f"  Stop Loss:   {signal.get('stop_loss','N/A')}")
        lines.append(f"  Take Profit: {signal.get('take_profit','N/A')}")
        reason = signal.get('reason','N/A')
        if len(reason) > 65:
            reason = reason[:62] + "..."
        lines.append(f"  Reason:      {reason}")
    else:
        lines.append("  Waiting for first signal...")

    # Risk Decision
    lines.append("")
    lines.append("[ RISK DECISION ]")
    lines.append("-" * 70)
    decision = read_risk_decision()
    if decision:
        approved = decision.get("approved", False)
        status   = "APPROVED" if approved else "REJECTED"
        sym      = "[OK] " if approved else "[!!] "
        lines.append(f"  {sym} Decision:  {status}")
        lines.append(f"  Reason:      {decision.get('reason','N/A')}")
        lines.append(f"  Time:        {decision.get('time','N/A')}")
    else:
        lines.append("  Waiting for risk assessment...")

    # Meta Reflection Panel
    lines.append("")
    lines.append("[ PHASE 4: META-EVALUATION (SELF-MODIFICATION) ]")
    lines.append("-" * 70)
    try:
        with open("self_reflection.json", "r") as f:
            reflections = json.load(f)
        current_sess = "UNKNOWN"
        try:
            with open("session_data.json", "r") as f:
                current_sess = json.load(f).get('session', "CLOSED")
        except Exception:
            current_sess = "CLOSED"
        
        if current_sess in reflections:
            override = reflections[current_sess]
            lines.append(f"  Active Session Override: {current_sess}")
            reason = override.get('reason','')
            lines.append(f"  Reasoning: {reason}")
            lines.append(f"  Confidence Set to: {override.get('min_confidence','')}% | Lot Scaler: {override.get('lot_multiplier','')}x")
        else:
            lines.append("  No dynamic overrides applied to current session.")
    except Exception:
        lines.append("  Waiting for Meta-Evaluator to analyze Black Box...")

    # Performance Panel
    lines.append("")
    lines.append("[ DAILY PERFORMANCE ]")
    lines.append("-" * 70)
    try:
        with open("logs/daily_summary.json", "r") as f:
            perf = json.load(f)
        lines.append(
            f"  Month {perf.get('trading_month',1)} Target: "
            f"{perf.get('target_percent',0)}% | "
            f"Balance: ${perf.get('current_balance',0):,.2f} | "
            f"Profit: ${perf.get('profit_today',0):,.2f}")
        lines.append(
            f"  Progress: {perf.get('progress_percent',0)}% of target | "
            f"Trades today: {perf.get('trades_today',0)} | "
            f"Target hit: {perf.get('target_hit',False)}")
            
        tokens = read_api_tracker()
        lines.append(f"  API Token Bucket: {tokens} inferences skipped today")
        
        profits = read_profit_trajectory()
        if profits:
            spark = generate_sparkline(profits)
            total = sum(profits)
            lines.append(f"  P/L Trajectory (15): {spark} ${total:.2f}")
    except Exception:
        lines.append("  Waiting for performance data...")

    # Open Trades
    lines.append("")
    lines.append("[ OPEN TRADES ]")
    lines.append("-" * 70)
    open_trades = read_open_trades()
    if open_trades:
        for trade in open_trades:
            sl_dist = trade.get('sl_distance', 0.0)
            lines.append(
                f"  Order {trade.get('order_id','N/A')} | "
                f"{trade.get('direction','')} {trade.get('symbol','')} | "
                f"Price: {trade.get('price','')} | "
                f"SL: {trade.get('stop_loss','')} | "
                f"TP: {trade.get('take_profit','')} | "
                f"SL Dist: {sl_dist} pts"
            )
    else:
        lines.append("  No open trades")

    # Trade History
    lines.append("")
    lines.append("[ TRADE HISTORY (Last 5) ]")
    lines.append("-" * 70)
    trade_log = read_trade_log()
    if trade_log:
        for trade in reversed(trade_log):
            lines.append(
                f"  {trade.get('time','')} | "
                f"{trade.get('direction','')} {trade.get('symbol','')} | "
                f"@ {trade.get('price','')} | "
                f"Lot: {trade.get('lot_size','')}"
            )
    else:
        lines.append("  No trades executed yet")

    # Agent Chat
    lines.append("")
    lines.append("[ AGENT CHAT LOG (Last 8 messages) ]")
    lines.append("-" * 70)
    chat = read_chat_log()
    for msg in chat[-8:]:
        agent    = msg.get("agent", "Unknown")
        message  = msg.get("message", "")
        time_str = msg.get("time", "")
        if len(message) > 60:
            message = message[:57] + "..."
        lines.append(f"  [{time_str[11:19]}] {agent:<22} {message}")

    # Heartbeat Panel
    lines.extend(build_heartbeat_panel())

    lines.append("")
    lines.append("=" * 70)
    lines.append("  Press CTRL+C to stop all agents")
    lines.append("=" * 70)
    lines.append("")

    return "\n".join(lines)

def build_heartbeat_panel():
    lines = []
    lines.append("")
    lines.append("[ AGENT HEARTBEATS ]")
    lines.append("-" * 70)
    try:
        heartbeats = get_agent_heartbeats()
        if heartbeats:
            for hb in heartbeats:
                agent = hb["agent"]
                status = hb["status"]
                # Handle both RAM (timestamp) and DB (last_seen) formats
                last_seen = hb.get("last_seen") or hb.get("timestamp", "N/A")
                if isinstance(last_seen, float):
                    from datetime import datetime
                    last_seen = datetime.fromtimestamp(last_seen).strftime("%Y-%m-%d %H:%M:%S")
                errors = hb.get("error_count", 0)
                icon = "[OK]" if status == "ALIVE" else "[!!]"
                err_str = f" ERR:{errors}" if errors > 0 else ""
                lines.append(f"  {icon} {agent:<25} {status:<8} {last_seen} {err_str}")
        else:
            lines.append("  No heartbeat data yet")
    except Exception as e:
        lines.append(f"  Error reading heartbeats: {e}")
    return lines

def main():
    console.clear()
    console.print("[bold cyan]AGI TRADING LAB - STARTING UP[/bold cyan]")
    console.print("")
    init_db()
    console.print("[green]SQLite database initialized[/green]")
    agents = [
        ("DataAgent",          "data_agent.py",          "cyan"),
        ("FearGreedAgent",     "fear_greed_agent.py",    "bright_magenta"),
        ("NotificationAgent",  "notification_agent.py",  "blue"),
        ("DerivAgent",         "deriv_agent.py",         "bright_cyan"),
        ("NewsAgent",          "news_agent.py",          "red"),
        ("SessionAgent",       "session_agent.py",       "bright_yellow"),
        ("PerformanceTracker", "performance_tracker.py", "bright_green"),
        ("MetaEvaluationAgent","meta_evaluation_agent.py","bright_red"),
        ("StrategyAgent",      "strategy_agent.py",      "green"),
        ("RiskAgent",          "risk_agent.py",          "yellow"),
        ("ExecutionAgent",     "execution_agent.py",     "magenta"),
        ("SupervisorAgent",    "supervisor_agent.py",    "bright_white"),
        ("DiagnosisAgent",     "diagnosis_agent.py",     "dark_orange"),
        ("ORBMonitor",         "orb_monitor.py",         "bright_blue"),
    ]

    console.print(f"Starting all {len(agents)} agents...")
    console.print("")

    for name, script, color in agents:
        console.print(f"  Starting [bold {color}]{name}[/bold {color}]...")
        process = run_agent(name, script)
        if process:
            thread = threading.Thread(
                target=stream_output,
                args=(name, process, color),
                daemon=True
            )
            thread.start()
            console.print(f"  [green]OK[/green] {name} started")
        else:
            console.print(f"  [red]FAILED[/red] {name} could not start")
        time.sleep(5)

    console.print("")
    console.print("[bold green]All agents started.[/bold green]")
    console.print("Switching to dashboard in 5 seconds...")
    time.sleep(5)

    # Circuit breaker: track restart counts per agent
    restart_counts = {}
    MAX_RESTARTS = 5

    try:
        while True:
            # Auto-restart crashed agents with circuit breaker
            for name, script, color in agents:
                proc = processes.get(name)
                if proc and proc.poll() is not None:
                    current_count = restart_counts.get(name, 0)
                    
                    if current_count >= MAX_RESTARTS:
                        logger.error(f"Circuit breaker: {name} exceeded {MAX_RESTARTS} restarts. Skipping.")
                        console.print(f"[bold red]Circuit breaker: {name} stopped after {MAX_RESTARTS} restarts[/bold red]")
                        continue
                    
                    # Exponential backoff: 15s, 30s, 60s, 120s, 240s
                    backoff = min(240, 15 * (2 ** current_count))
                    console.print(f"[yellow]Agent {name} died. Restart #{current_count + 1} in {backoff}s...[/yellow]")
                    time.sleep(backoff)
                    
                    new_proc = run_agent(name, script)
                    if new_proc:
                        thread = threading.Thread(
                            target=stream_output,
                            args=(name, new_proc, color),
                            daemon=True
                        )
                        thread.start()
                        processes[name] = new_proc
                        restart_counts[name] = current_count + 1
                        console.print(f"[green]Agent {name} restarted (attempt {current_count + 1})[/green]")
            
            os.system("cls")
            dashboard = build_dashboard()
            print(dashboard)
            time.sleep(15)

    except KeyboardInterrupt:
        console.print("")
        console.print("[bold red]Stopping all agents...[/bold red]")
        for name, process in processes.items():
            try:
                process.terminate()
                console.print(f"  Stopped {name}")
            except Exception:
                pass
        console.print("")
        console.print("[bold green]All agents stopped. Goodbye.[/bold green]")

if __name__ == "__main__":
    main()