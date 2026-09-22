"""
Trading Bot Monitoring Dashboard with Scalping Mode
Quick status check for all system components + mode selection
"""

import os
import json
import MetaTrader5 as mt5
from datetime import datetime
import time

WORKING_DIR = r"C:\Users\Administrator\Desktop\ai_trading_lab-claude"

# Scalping configuration
SCALPING_MODE = False
SCALP_SYMBOL = "XAUUSD"  # Gold for scalping
SCALP_TP_USD = 1.0  # Take profit in USD
SCALP_MAX_TRADES_PER_MIN = 50
SCALP_MIN_PROFIT_USD = 0.5
SCALP_INTERVAL_SECONDS = 1.2  # Allow ~50 trades per minute

# Scalping state tracking
_scalp_trades_this_min = 0
_scalp_next_trade_allowed = 0
_scalp_mode_start_time = time.time()


def get_status():
    """Gather all system status information"""
    status = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mt5": {"connected": False, "balance": 0, "equity": 0, "profit": 0},
        "session": {"name": "UNKNOWN", "mode": "UNKNOWN", "good_to_trade": False},
        "confidence": {},
        "open_trades": 0,
        "paused": False,
        "risk": {"daily_pnl": 0, "drawdown": 0},
        "scalp": {
            "mode": SCALPING_MODE,
            "symbol": SCALP_SYMBOL,
            "tp_usd": SCALP_TP_USD,
            "max_trades_per_min": SCALP_MAX_TRADES_PER_MIN,
            "min_profit_usd": SCALP_MIN_PROFIT_USD,
            "trades_this_min": 0,
            "next_trade_allowed": 0,
        }
    }
    
    # MT5 status
    if mt5.initialize():
        account = mt5.account_info()
        if account:
            status["mt5"]["connected"] = True
            status["mt5"]["balance"] = account.balance
            status["mt5"]["equity"] = account.equity
            status["mt5"]["profit"] = account.profit
        mt5.shutdown()
    
    # Session status
    try:
        from session_manager import get_session_info
        session = get_session_info()
        status["session"]["name"] = session["session"]
        status["session"]["mode"] = session["mode"]
        status["session"]["good_to_trade"] = session["good_to_trade"]
        status["session"]["min_confidence"] = session["min_confidence"]
    except:
        pass
    
    # Confidence optimizer
    try:
        from confidence_optimizer import get_effective_confidence
        for sess in ["LONDON", "TOKYO", "SYDNEY"]:
            conf = get_effective_confidence(sess, "Volatility 75 Index")
            status["confidence"][sess] = conf
    except:
        pass
    
    # Open trades
    try:
        with open(os.path.join(WORKING_DIR, "open_trades.json"), "r") as f:
            trades = json.load(f)
            status["open_trades"] = len(trades)
    except:
        pass
    
    # Paused status
    status["paused"] = os.path.exists(os.path.join(WORKING_DIR, "paused.flag"))
    
    # Scalping state
    try:
        with open(os.path.join(WORKING_DIR, "scalp_state.json"), "r") as f:
            scalp_state = json.load(f)
            status["scalp"]["trades_this_min"] = scalp_state.get("trades_this_min", 0)
            status["scalp"]["next_trade_allowed"] = scalp_state.get("next_trade_allowed", 0)
    except:
        pass
    
    # Normal trade state
    try:
        with open(os.path.join(WORKING_DIR, "normal_trade_state.json"), "r") as f:
            normal_state = json.load(f)
            status["normal"] = normal_state
    except:
        status["normal"] = {"mode": "NORMAL", "active": False}
    
    return status


def print_dashboard(status):
    """Print formatted dashboard"""
    print()
    print("=" * 70)
    print("AGI TRADING LAB - MONITORING DASHBOARD WITH SCALPING")
    print("=" * 70)
    print(f"Time: {status['timestamp']}")
    print()
    
    # Mode Selection
    scalp_mode = status["scalp"]["mode"]
    normal_mode = status["normal"].get("mode", "NORMAL")
    is_scalp_active = scalp_mode and normal_mode == "NORMAL"
    mode_name = "SCALPING" if is_scalp_active else ("NORMAL" if not is_scalp_active and not scalp_mode else "SCALPING")
    
    print("[MODE SELECTION]")
    print(f"  Active Mode: {mode_name}")
    if is_scalp_active:
        print(f"  → Scalping mode: Gold (XAUUSD) with tight TP")
        print(f"  → Max 50 trades/min, min profit ${status['scalp']['min_profit_usd']} USD")
        print(f"  → TP: ${status['scalp']['tp_usd']} USD")
    else:
        print(f"  → Normal trade mode: Multi-asset strategy")
    print()
    
    # MT5 Status
    mt5 = status["mt5"]
    if mt5["connected"]:
        print("[MT5] Connected")
        print(f"  Balance:  ${mt5['balance']:,.2f}")
        print(f"  Equity:   ${mt5['equity']:,.2f}")
        print(f"  Profit:   ${mt5.get('profit', 0):,.2f}")
    else:
        print("[MT5] DISCONNECTED")
    print()
    
    # Session Status
    sess = status["session"]
    print("[SESSION]")
    print(f"  Name:        {sess['name']}")
    print(f"  Mode:        {sess['mode']}")
    print(f"  Good to Trade: {'YES' if sess['good_to_trade'] else 'NO'}")
    print(f"  Min Confidence: {sess.get('min_confidence', 'N/A')}")
    print()
    
    # Confidence Optimizer
    print("[CONFIDENCE OPTIMIZER]")
    for name, conf in status["confidence"].items():
        print(f"  {name}: {conf}")
    print()
    
    # Open Trades
    print("[OPEN TRADES]")
    print(f"  Count: {status['open_trades']}")
    print()
    
    # Scalping State
    print("[SCALPING STATE]")
    print(f"  Trades this minute: {status['scalp']['trades_this_min']}/{status['scalp']['max_trades_per_min']}")
    if status['scalp']['next_trade_allowed'] > 0:
        remaining = status['scalp']['next_trade_allowed'] - int(time.time() * 1000)
        print(f"  Next trade allowed in: ~{max(0, remaining//1000)}s")
    print()
    
    # System Status
    print("[SYSTEM]")
    print(f"  Status: {'PAUSED' if status['paused'] else 'ACTIVE'}")
    print()
    
    print("=" * 70)
    print("Commands: /scalp /normal /gold /status /risk /help")
    print("=" * 70)
    print()


def update_scalp_state(trades_this_min, next_trade_allowed):
    """Update scalping state file"""
    scalp_state = {
        "trades_this_min": trades_this_min,
        "next_trade_allowed": next_trade_allowed
    }
    try:
        with open(os.path.join(WORKING_DIR, "scalp_state.json"), "w") as f:
            json.dump(scalp_state, f, indent=2)
    except:
        pass


def set_scalping_mode(enabled=True):
    """Set scalping mode"""
    global SCALPING_MODE
    SCALPING_MODE = enabled
    update_scalp_state(0, 0)
    print(f"[SETTING] Scalping mode {'ENABLED' if enabled else 'DISABLED'}")


def set_scalp_symbol(symbol):
    """Set scalping symbol"""
    global SCALP_SYMBOL
    SCALP_SYMBOL = symbol
    print(f"[SETTING] Scalping symbol set to: {symbol}")
    # Auto-select gold for scalping if not already gold
    if symbol.upper() != "XAUUSD":
        print(f"[INFO] For scalping, gold (XAUUSD) is recommended for best results")


def set_scalp_tp(tp_usd):
    """Set scalping take profit in USD"""
    global SCALP_TP_USD
    SCALP_TP_USD = tp_usd
    print(f"[SETTING] Scalping TP set to: ${tp_usd} USD")
    # Enforce minimum 0.5 USD TP for scalping
    if SCALP_TP_USD < 0.5:
        SCALP_TP_USD = 0.5
        print(f"[SETTING] Minimum TP enforced: ${SCALP_TP_USD} USD")


def cmd_scalp():
    """Enable scalping mode"""
    set_scalping_mode(True)


def cmd_normal():
    """Disable scalping, return to normal mode"""
    set_scalping_mode(False)


def cmd_gold():
    """Set gold as scalping symbol"""
    set_scalp_symbol("XAUUSD")


def cmd_help():
    """Show help commands"""
    print("""
[COMMANDS]
/scalp       - Enable scalping mode (trade gold with tight TP, up to 50 trades/min)
/normal      - Disable scalping, return to normal multi-asset trade mode
/gold        - Set gold (XAUUSD) as scalping symbol
/asset       - List available assets for normal trade
/status      - Show this dashboard
/risk        - Show risk settings
/help        - Show this help
""")


def cmd_asset():
    """List available assets for normal trade"""
    try:
        from session_manager import get_session_info
        session = get_session_info()
        symbols = session.get("symbols", ["EURUSD"])
        primary = session.get("primary_symbol", "EURUSD")
        print(f"\nAvailable assets for normal trade (Session: {session['session']}):")
        for i, s in enumerate(symbols, 1):
            marker = " *" if s == primary else ""
            print(f"  {i}. {s}{marker}")
        print(f"\nPrimary: {primary}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    status = get_status()
    print_dashboard(status)
    
    # Simple command loop
    while True:
        try:
            cmd = input("\nEnter command: ").strip().lower()
            if cmd == "/scalp":
                cmd_scalp()
            elif cmd == "/normal":
                cmd_normal()
            elif cmd == "/gold":
                cmd_gold()
            elif cmd == "/asset":
                cmd_asset()
            elif cmd == "/status":
                status = get_status()
                print_dashboard(status)
            elif cmd == "/risk":
                print_risk_status()
            elif cmd == "/help":
                cmd_help()
            elif cmd == "/exit" or cmd == "quit":
                break
            else:
                print(f"Unknown command: {cmd}. Type /help for options.")
        except KeyboardInterrupt:
            break