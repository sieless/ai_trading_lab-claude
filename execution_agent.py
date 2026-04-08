# ============================================
# EXECUTION AGENT - PHASE 1
# Implements FileLock for thread safety
# ============================================

import MetaTrader5 as mt5
import json
import time
import os
from datetime import datetime
from filelock import FileLock
from config import CHAT_LOG, LOT_SIZE, TRADE_LOG, MAX_OPEN_TRADES
from state_manager import log_trade_open, log_trade_close, log_execution_mistake

MAX_SAME_DIRECTION_PER_SYMBOL = 2
STALE_SIGNAL_THRESHOLD_PCT = 0.3

# ============================================
# FILE HELPERS (WITH FILELOCK)
# ============================================
def read_risk_decision():
    try:
        with FileLock("risk_decision.json.lock", timeout=5):
            with open("risk_decision.json", "r") as f:
                return json.load(f)
    except:
        return None

def read_chat():
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "r") as f:
                return json.load(f)
    except:
        return []

def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent":   "ExecutionAgent",
        "message": message,
        "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "w") as f:
                json.dump(chat, f, indent=2)
    except Exception as e:
        print(f"Error writing to chat log: {e}")

def log_trade(trade_info):
    os.makedirs("logs", exist_ok=True)
    try:
        with FileLock(f"{TRADE_LOG}.lock", timeout=5):
            with open(TRADE_LOG, "a") as f:
                f.write(json.dumps(trade_info) + "\n")
    except Exception as e:
        print(f"Error logging trade: {e}")

def save_open_trades(trades):
    try:
        with FileLock("open_trades.json.lock", timeout=5):
            with open("open_trades.json", "w") as f:
                json.dump(trades, f, indent=2)
    except Exception as e:
        print(f"Error saving open trades: {e}")

# ============================================
# WATCHFUL EYE - Active Trade Management
# ============================================
def manage_open_trades():
    positions = mt5.positions_get()
    if positions is None: return

    for pos in positions:
        symbol = pos.symbol
        direction = "BUY" if pos.type == 0 else "SELL"
        current_price = pos.price_current
        sl = pos.sl
        tp = pos.tp
        ticket = pos.ticket
        
        info = mt5.symbol_info(symbol)
        if info is None: continue
        
        stops_level = info.trade_stops_level
        # Trail distance must be legally executable by broker
        safe_distance = max(100, stops_level + 10)
        trail_distance = safe_distance * info.point 
        
        new_sl = sl
        
        # ---------------------------------------------
        # MANUAL TRADE ASSIMILATION & MITIGATION
        # ---------------------------------------------
        if sl == 0.0:
            # If manual trade has no protection, establish a safe lagging stop to prevent total account blowout
            mitigation_dist = max(500, stops_level + 10)
            if direction == "BUY":
                new_sl = pos.price_open - (mitigation_dist * info.point) # Cap initial loss legally
            elif direction == "SELL":
                new_sl = pos.price_open + (mitigation_dist * info.point)
        
        if direction == "BUY":
            potential_sl = current_price - trail_distance
            if potential_sl > sl and (sl == 0 or current_price > pos.price_open + trail_distance):
                new_sl = potential_sl
        elif direction == "SELL":
            potential_sl = current_price + trail_distance
            if (sl == 0 or potential_sl < sl) and current_price < pos.price_open - trail_distance:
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

# ============================================
# SYNC OPEN TRADES WITH METATRADER
# ============================================
def sync_open_trades():
    try:
        # Load previous to check for closures
        with FileLock("open_trades.json.lock", timeout=5):
            with open("open_trades.json", "r") as f:
                previous_trades = json.load(f)
    except:
        previous_trades = []

    try:
        positions = mt5.positions_get()
        if positions is None: positions = []

        current_tickets = {pos.ticket for pos in positions}
        
        # Check for closed trades (Phase 3 Logging)
        for pt in previous_trades:
            if pt["order_id"] not in current_tickets:
                history = mt5.history_deals_get(position=pt["order_id"])
                if history:
                    exit_deal = history[-1]
                    log_trade_close(pt["order_id"], exit_deal.price, exit_deal.profit, "MT5 Close (SL/TP/Manual)")

        current_trades = []
        for pos in positions:
            sl_dist = 0.0
            info = mt5.symbol_info(pos.symbol)
            if info and pos.sl > 0:
                sl_dist = round(abs(pos.price_current - pos.sl) / info.point, 1)

            current_trades.append({
                "order_id":    pos.ticket,
                "symbol":      pos.symbol,
                "direction":   "BUY" if pos.type == 0 else "SELL",
                "price":       pos.price_open,
                "stop_loss":   pos.sl,
                "take_profit": pos.tp,
                "lot_size":    pos.volume,
                "profit":      round(pos.profit, 2),
                "sl_distance": sl_dist,
                "time":        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status":      "open"
            })

        save_open_trades(current_trades)
        return len(current_trades)
    except Exception as e:
        print(f"  Sync error: {e}")
        return 0

def count_same_direction(symbol, direction):
    try:
        positions = mt5.positions_get(symbol=symbol)
        if not positions: return 0
        direction_type = 0 if direction == "BUY" else 1
        return sum(1 for p in positions if p.type == direction_type)
    except:
        return 0

def detect_filling_mode(symbol):
    symbol_info = mt5.symbol_info(symbol)
    if symbol_info is None: return mt5.ORDER_FILLING_RETURN
    filling_type = symbol_info.filling_mode
    if filling_type == 1: return mt5.ORDER_FILLING_FOK
    elif filling_type == 2: return mt5.ORDER_FILLING_IOC
    else: return mt5.ORDER_FILLING_RETURN

def validate_trade(symbol, direction, stop_loss, take_profit, price, signal_entry, burst_requested=1):
    errors = []
    info = mt5.symbol_info(symbol)
    if info is None:
        errors.append(f"Symbol {symbol} not found")
        return False, errors

    if not info.visible: mt5.symbol_select(symbol, True)
    if price <= 0: errors.append("Invalid live price")

    # Stale signal check
    if signal_entry > 0 and price > 0:
        price_change_pct = abs(price - signal_entry) / signal_entry * 100
        if price_change_pct > STALE_SIGNAL_THRESHOLD_PCT:
            errors.append(f"Stale signal: price moved {price_change_pct:.2f}% since signal")

    same_dir = count_same_direction(symbol, direction)
    effective_max = MAX_SAME_DIRECTION_PER_SYMBOL if burst_requested == 1 else 150
    if same_dir >= effective_max:
        errors.append(f"Already {same_dir} {direction} trades open on {symbol}")

    if errors: return False, errors
    return True, []

def place_trade(signal, lot_size):
    symbol        = signal.get("symbol", "EURUSD.0")
    direction     = signal.get("signal", "HOLD").upper()
    stop_loss     = float(signal.get("stop_loss", 0))
    take_profit   = float(signal.get("take_profit", 0))
    signal_entry  = float(signal.get("entry", 0))

    if direction not in ["BUY", "SELL"]: return False, "Signal is HOLD"

    mt5.symbol_select(symbol, True)
    time.sleep(0.5)

    tick = mt5.symbol_info_tick(symbol)
    if tick is None: return False, f"Could not get live price for {symbol}"

    if direction == "BUY":
        order_type = mt5.ORDER_TYPE_BUY
        price      = tick.ask
    else:
        order_type = mt5.ORDER_TYPE_SELL
        price      = tick.bid

    info = mt5.symbol_info(symbol)
    if info is None: return False, f"Could not get symbol info for {symbol}"

    # Normalize Stop Loss and Take Profit to avoid Error 10016
    point = info.point
    digits = info.digits
    stops_level = info.trade_stops_level
    min_dist = max(stops_level + 2, 5) * point
    
    if direction == "BUY":
        if stop_loss > 0 and stop_loss > price - min_dist:
            stop_loss = price - min_dist
        if take_profit > 0 and take_profit < price + min_dist:
            take_profit = price + min_dist
    else:
        if stop_loss > 0 and stop_loss < price + min_dist:
            stop_loss = price + min_dist
        if take_profit > 0 and take_profit > price - min_dist:
            take_profit = price - min_dist
            
    stop_loss = round(stop_loss, digits) if stop_loss > 0 else 0.0
    take_profit = round(take_profit, digits) if take_profit > 0 else 0.0

    burst_requested = signal.get("burst_count", 1)
    valid, errors = validate_trade(symbol, direction, stop_loss, take_profit, price, signal_entry, burst_requested)
    if not valid: return False, "Validation failed: " + " | ".join(errors)

    filling = detect_filling_mode(symbol)

    request = {
        "action":       mt5.TRADE_ACTION_DEAL,
        "symbol":       symbol,
        "volume":       lot_size,
        "type":         order_type,
        "price":        round(price, digits),
        "sl":           stop_loss,
        "tp":           take_profit,
        "deviation":    100,
        "magic":        123456,
        "comment":      "AGI Trading Lab",
        "type_time":    mt5.ORDER_TIME_GTC,
        "type_filling": filling,
    }

    result = mt5.order_send(request)
    if result is None: 
        err = f"No response from MetaTrader. Error: {mt5.last_error()}"
        log_execution_mistake("ExecutionAgent", "Broker Timeout", err, "Aborted trade placement")
        return False, err

    if result.retcode == mt5.TRADE_RETCODE_DONE:
        trade_info = {
            "order_id":    result.order,
            "symbol":      symbol,
            "direction":   direction,
            "price":       result.price,
            "stop_loss":   stop_loss,
            "take_profit": take_profit,
            "lot_size":    lot_size,
            "time":        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status":      "open"
        }
        log_trade_open(trade_info) # Phase 3: Telemetry
        return True, trade_info

    err = f"Order failed - code {result.retcode}: {result.comment}"
    log_execution_mistake("ExecutionAgent", "Broker Rejection", err, "Discarded invalid signal")
    return False, err

def run():
    print("=" * 55)
    print("EXECUTION AGENT - PHASE 1")
    print("FileLock Protection: Active")
    print("=" * 55)

    if not mt5.initialize():
        print("ERROR: Could not connect to MetaTrader 5")
        return

    last_decision_time = None

    while True:
        try:
            manage_open_trades()
            actual_open = sync_open_trades()
            decision = read_risk_decision()

            if not decision:
                time.sleep(10)
                continue

            decision_time = decision.get("time", "")
            approved      = decision.get("approved", False)

            if decision_time == last_decision_time:
                time.sleep(10)
                continue

            last_decision_time = decision_time

            if not approved:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Rejected: {decision.get('reason', 'unknown')[:60]}")
                continue

            signal = decision.get("signal", {})
            burst_count = signal.get("burst_count", 1)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] APPROVED - placing {signal.get('signal')} on {signal.get('symbol')} (Burst: {burst_count})")

            if burst_count > 1:
                print(f"  [BURST INITIATED] Blasting {burst_count} concurrent high-frequency signals!")
            
            success = False
            for _ in range(burst_count):
                approved_lot = decision.get("lot_size", LOT_SIZE)
                success, result = place_trade(signal, approved_lot)
                if success:
                    print(f"  TRADE PLACED | Order ID: {result['order_id']}")
                    log_trade(result)
                else:
                    print(f"  TRADE FAILED: {result}")
                    post_to_chat(f"MT5 ERROR: {result}")
            
            sync_open_trades()
            if success:
                post_to_chat(f"Executed {burst_count} trades: {signal.get('signal')} {signal.get('symbol')} (Lot: {approved_lot})")

            time.sleep(5) # Prevent rapid loop exhaustion

        except KeyboardInterrupt:
            print("\nExecution Agent stopped")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

    mt5.shutdown()

if __name__ == "__main__":
    run()