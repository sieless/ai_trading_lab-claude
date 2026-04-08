# ============================================
# RISK AGENT - PHASE 1
# Includes news safety check and Thread-Safe I/O
# ============================================

import json
import time
from datetime import datetime
from filelock import FileLock
from config import (CHAT_LOG, MAX_RISK_PERCENT, STOP_LOSS_PERCENT,
                    TAKE_PROFIT_PERCENT, MAX_OPEN_TRADES, LOT_SIZE,
                    ACCOUNT_BALANCE, RISK_PER_TRADE)
from market_utils import calculate_lot_size, is_good_time_to_trade

def read_signal():
    try:
        with FileLock("latest_signal.json.lock", timeout=5):
            with open("latest_signal.json", "r") as f:
                return json.load(f)
    except Exception as e:
        return None

def read_chat():
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "r") as f:
                return json.load(f)
    except Exception as e:
        return []

def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent": "RiskAgent",
        "message": message,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "w") as f:
                json.dump(chat, f, indent=2)
    except Exception as e:
        print(f"Error writing chat: {e}")

def count_open_trades():
    try:
        with FileLock("open_trades.json.lock", timeout=5):
            with open("open_trades.json", "r") as f:
                return len(json.load(f))
    except Exception as e:
        return 0

def read_session():
    try:
        with FileLock("session_data.json.lock", timeout=5):
            with open("session_data.json", "r") as f:
                return json.load(f)
    except Exception as e:
        return None

def check_news_safety(session_mode, symbol):
    if "Index" in symbol or "Boom" in symbol or "Crash" in symbol or "Volatility" in symbol:
        return True, f"News ignored (Synthetic Asset: {symbol})"
    if session_mode in ["SCALP", "AGGRESSIVE_SCALP"]:
        return True, "News ignored (MICRO-SCALPING Mode Active)"
        
    try:
        with FileLock("news_data.json.lock", timeout=5):
            with open("news_data.json", "r") as f:
                news_data = json.load(f)
        impact = news_data.get("impact", {})
        safe   = impact.get("safe_to_trade", True)
        reason = impact.get("reason", "No news data")
        level  = impact.get("overall_impact", "LOW")
        if not safe:
            return False, f"News blocked: {level} impact - {reason}"
        return True, f"News clear: {level} impact - safe to trade"
    except Exception as e:
        return True, "No news data file - proceeding with caution"

def check_fear_greed():
    """
    Adjust risk based on market fear and greed.
    Extreme readings on either end increase caution.
    """
    try:
        with open("fear_greed_data.json", "r") as f:
            fg = json.load(f)
        interp    = fg.get("interpretation", {})
        risk_level = interp.get("risk_level", "MEDIUM")
        sentiment  = interp.get("sentiment", "NEUTRAL")
        value      = fg.get("fear_greed", {}).get("value", 50)

        if risk_level == "HIGH":
            return False, (
                f"Fear/Greed HIGH risk: {sentiment} "
                f"({value}/100) - reducing exposure"
            )
        return True, (
            f"Fear/Greed OK: {sentiment} ({value}/100)"
        )
    except:
        return True, "Fear/Greed: No data - proceeding normally"
    
def save_risk_decision(decision):
    try:
        with FileLock("risk_decision.json.lock", timeout=5):
            with open("risk_decision.json", "w") as f:
                json.dump(decision, f, indent=2)
    except Exception as e:
        print(f"Error saving risk decision: {e}")

# --- Validation Logic ---
def check_signal_type(signal):
    sig = signal.get("signal", "HOLD").upper()
    if sig == "HOLD": return False, "Signal is HOLD - no trade needed"
    if sig not in ["BUY", "SELL"]: return False, f"Unknown signal type: {sig}"
    return True, f"Signal type valid: {sig}"

def check_session_confidence(signal):
    session    = read_session()
    confidence = signal.get("confidence", 0)
    min_conf   = session.get("min_confidence", 55) if session else 55
    if confidence < min_conf:
        return False, f"Confidence {confidence}% below session minimum {min_conf}%"
    return True, f"Confidence acceptable ({confidence}%)"

def check_stop_loss_distance(signal, session_mode):
    try:
        entry     = float(signal["entry"])
        stop_loss = float(signal["stop_loss"])
        if entry == 0 or stop_loss == 0: return False, "Entry or stop loss price is zero"
        distance = abs(entry - stop_loss) / entry * 100
        burst_requested = signal.get("burst_count", 1)
        # Allow tighter SL for burst scalping or SCALP session mode
        if burst_requested > 1 or session_mode in ["SCALP", "AGGRESSIVE_SCALP"]:
            min_dist = 0.001
        else:
            min_dist = 0.1
        if distance < min_dist: return False, f"Stop loss too close ({distance:.2f}%, min {min_dist}%)"
        return True, f"Stop loss distance OK ({distance:.2f}% away)"
    except:
        return False, "Could not calculate stop loss distance"

def check_take_profit(signal, session_mode):
    try:
        entry       = float(signal["entry"])
        take_profit = float(signal["take_profit"])
        stop_loss   = float(signal["stop_loss"])
        if take_profit == 0: return False, "Take profit is not set"
        tp_distance = abs(take_profit - entry)
        sl_distance = abs(entry - stop_loss)
        if session_mode not in ["SCALP", "AGGRESSIVE_SCALP"] and tp_distance < sl_distance: 
            return False, "Take profit closer than stop loss - bad risk/reward"
        ratio = tp_distance / sl_distance if sl_distance > 0 else 0
        return True, f"Risk/Reward ratio OK (1:{ratio:.1f})"
    except:
        return False, "Could not calculate take profit"

def check_trading_hours(signal):
    session = read_session()
    if session:
        if not session.get("good_to_trade", True):
            return False, f"Session closed: {session.get('session','UNKNOWN')}"
        return True, f"Session OK: {session.get('session','UNKNOWN')}"
    
    symbol = signal.get("symbol", "EURUSD")
    good_time, reason = is_good_time_to_trade(symbol)
    if not good_time: return False, f"Bad trading hours: {reason}"
    return True, f"Trading hours OK: {reason}"

def run():
    print("=" * 55)
    print("RISK AGENT - PHASE 1")
    print("FileLock Protection: Active")
    print("=" * 55)
    print(f"  Max Open Trades: {MAX_OPEN_TRADES}")
    print(f"  Account Balance: ${ACCOUNT_BALANCE}")
    print(f"  Risk Per Trade:  {MAX_RISK_PERCENT}%\n")

    last_checked_signal = None

    while True:
        try:
            signal = read_signal()

            if not signal:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Waiting for signal from Strategy Agent...")
                time.sleep(10)
                continue

            signal_key = f"{signal.get('signal')}{signal.get('entry')}{signal.get('symbol')}"
            if signal_key == last_checked_signal:
                time.sleep(10)
                continue

            last_checked_signal = signal_key

            print(f"[{datetime.now().strftime('%H:%M:%S')}] Checking: {signal.get('signal')} {signal.get('symbol')} @ {signal.get('entry')}\n")

            session_data = read_session()
            session_mode = session_data.get("mode", "SWING") if session_data else "SWING"

            checks = [
                ("Signal Type",   *check_signal_type(signal)),
                ("Session Conf",  *check_session_confidence(signal)),
                ("Stop Loss",     *check_stop_loss_distance(signal, session_mode)),
                ("Take Profit",   *check_take_profit(signal, session_mode)),
                ("Trading Hours", *check_trading_hours(signal)),
                ("News Safety",   *check_news_safety(session_mode, signal.get("symbol", "EURUSD")))
            ]

            open_trades = count_open_trades()
            burst_requested = signal.get("burst_count", 1)
            effective_max_trades = MAX_OPEN_TRADES if burst_requested == 1 else MAX_OPEN_TRADES + burst_requested
            
            if open_trades >= effective_max_trades:
                checks.append(("Open Trades", False, f"Too many open trades ({open_trades}/{effective_max_trades})"))
            else:
                checks.append(("Open Trades", True, f"Open trades OK ({open_trades}/{effective_max_trades})"))

            all_passed = True
            for check_name, passed, message in checks:
                status = "PASS" if passed else "FAIL"
                print(f"  [{status}] {check_name}: {message}")
                if not passed: all_passed = False

            print()

            if all_passed:
                session     = read_session()
                multiplier  = session.get("lot_multiplier", 1.0) if session else 1.0

                # High-Conviction Asymmetric Risk Sizing (The "Golden Trade")
                confidence = signal.get("confidence", 0)
                if confidence >= 85:
                    multiplier *= 3.0
                    print(f"  [GOLDEN TRADE DETECTED] {confidence}% Conviction! Asymmetric Risk multiplier applied: 3.0x")

                lot = calculate_lot_size(
                    signal.get("symbol", "EURUSD"),
                    float(signal.get("entry", 0)),
                    float(signal.get("stop_loss", 0)),
                    ACCOUNT_BALANCE,
                    MAX_RISK_PERCENT
                )
                lot = max(0.01, round(lot * multiplier, 2))
                
                decision = {
                    "approved": True,
                    "signal":   signal,
                    "lot_size": lot,
                    "reason":   "All risk checks passed",
                    "time":     datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                print(f"  DECISION: APPROVED | Lot size: {lot}")
                post_to_chat(f"APPROVED: {signal.get('signal')} {signal.get('symbol')} @ {signal.get('entry')} | Lot: {lot}")
            else:
                failed = [c[2] for c in checks if not c[1]]
                decision = {
                    "approved": False,
                    "signal":   signal,
                    "lot_size": 0,
                    "reason":   " | ".join(failed),
                    "time":     datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                print(f"  DECISION: REJECTED - {decision['reason']}")
                post_to_chat(f"REJECTED: {signal.get('signal')} {signal.get('symbol')} | {decision['reason']}")

            save_risk_decision(decision)
            print("-" * 55 + "\n")

        except KeyboardInterrupt:
            print("\nRisk Agent stopped by user")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    run()