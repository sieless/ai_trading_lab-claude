# ============================================
# PERFORMANCE TRACKER - PHASE 3
# Self-Reflection Engine. Acts as the AI's Coach
# by analyzing MT5 history and finding weak points.
# ============================================

import MetaTrader5 as mt5
import json
import time
import os
from datetime import datetime, timedelta
from filelock import FileLock
from config import CHAT_LOG, MONTHLY_TARGETS, STARTING_BALANCE
from state_manager import heartbeat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("PerformanceTracker")

def post_to_chat(message):
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            try:
                with open(CHAT_LOG, "r") as f: chat = json.load(f)
            except: chat = []
            chat.append({
                "agent": "PerformanceCoach", "message": message,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open(CHAT_LOG, "w") as f: json.dump(chat[-50:], f, indent=2)
    except: pass

def get_recent_performance(days=7):
    """Pulls recent closed deals from MT5 and calculates win rates."""
    now = datetime.now()
    from_date = now - timedelta(days=days)
    
    deals = mt5.history_deals_get(from_date, now)
    if deals is None or len(deals) == 0:
        return None
    
    # Filter for actual trades (exclude deposits/withdrawals type 2)
    trades = [d for d in deals if d.type in (mt5.DEAL_TYPE_BUY, mt5.DEAL_TYPE_SELL) and d.entry == mt5.DEAL_ENTRY_OUT]
    
    if not trades:
        return None

    wins = [t for t in trades if t.profit > 0]
    losses = [t for t in trades if t.profit < 0]
    
    win_rate = (len(wins) / len(trades)) * 100 if trades else 0
    total_profit = sum(t.profit for t in trades)
    
    # Analyze symbol performance
    symbol_stats = {}
    for t in trades:
        sym = t.symbol
        if sym not in symbol_stats:
            symbol_stats[sym] = {"trades": 0, "wins": 0, "profit": 0.0}
        symbol_stats[sym]["trades"] += 1
        symbol_stats[sym]["profit"] += t.profit
        if t.profit > 0:
            symbol_stats[sym]["wins"] += 1

    worst_symbol = None
    worst_profit = 0
    for sym, stats in symbol_stats.items():
        if stats["profit"] < worst_profit:
            worst_profit = stats["profit"]
            worst_symbol = sym

    return {
        "total_trades": len(trades),
        "win_rate": round(win_rate, 2),
        "total_profit": round(total_profit, 2),
        "worst_symbol": worst_symbol,
        "symbol_stats": symbol_stats
    }

def generate_reflection(perf):
    """Creates actionable advice for the Strategy Agent based on stats."""
    if not perf:
        return "No recent closed trades to reflect on. Follow standard strategy."
    
    reflection = f"Recent Win Rate is {perf['win_rate']}%. Total PnL: ${perf['total_profit']}. "
    
    if perf['win_rate'] < 40:
        reflection += "System is currently underperforming. INCREASE your confidence threshold by 10%. Demand perfectly aligned indicators. "
    elif perf['win_rate'] > 70:
        reflection += "System is performing very well. Strategy is aligned with current market conditions. "
        
    if perf['worst_symbol']:
        stats = perf['symbol_stats'][perf['worst_symbol']]
        win_rate = (stats['wins'] / stats['trades']) * 100
        reflection += f"WARNING: {perf['worst_symbol']} is our worst performer (Win Rate: {win_rate:.0f}% over {stats['trades']} trades). AVOID trading {perf['worst_symbol']} unless macro trend is exceptionally clear."

    return reflection

def save_reflection(reflection_text, stats):
    data = {
        "reflection": reflection_text,
        "stats": stats,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    try:
        with FileLock("coach_reflection.json.lock", timeout=5):
            with open("coach_reflection.json", "w") as f:
                json.dump(data, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving reflection: {e}")

def update_daily_summary():
    account_info = mt5.account_info()
    if account_info is None:
        return
    current_balance = account_info.balance
    
    now = datetime.now()
    start_of_day = datetime(now.year, now.month, now.day)
    deals = mt5.history_deals_get(start_of_day, now)
    
    profit_today = 0.0
    trades_today = 0
    if deals:
        for d in deals:
            if d.entry == mt5.DEAL_ENTRY_OUT:
                profit_today += d.profit
                trades_today += 1
                
    target_percent = MONTHLY_TARGETS.get(1, 50)
    # Use actual starting balance from account if available, else config
    actual_starting_balance = getattr(update_daily_summary, '_starting_balance', None)
    if actual_starting_balance is None:
        actual_starting_balance = current_balance - profit_today  # Approximate
        update_daily_summary._starting_balance = actual_starting_balance
    
    target_profit = actual_starting_balance * (target_percent / 100)
    current_total_profit = current_balance - actual_starting_balance
    progress_percent = round((current_total_profit / target_profit) * 100, 1) if target_profit > 0 else 0
    # Cap progress at reasonable bounds
    progress_percent = max(-1000, min(1000, progress_percent))
    target_hit = current_total_profit >= target_profit
    
    summary = {
        "date": now.strftime("%Y-%m-%d"),
        "trading_month": 1,
        "target_percent": target_percent,
        "starting_balance": actual_starting_balance,
        "current_balance": current_balance,
        "profit_today": round(profit_today, 2),
        "progress_percent": progress_percent,
        "trades_today": trades_today,
        "target_hit": target_hit
    }
    
    try:
        with open("logs/daily_summary.json", "w") as f:
            json.dump(summary, f, indent=2)
    except:
        pass

def run():
    logger.info("PerformanceTracker started")
    start_health_server("PerformanceTracker", 8089)
    
    if not mt5.initialize():
        logger.error("ERROR: Could not connect to MetaTrader 5")
        return

    last_reflection = 0

    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("PerformanceTracker", pid=os.getpid())
                _last_hb = now
            # High-Frequency Balance Poller (15s)
            update_daily_summary()

            # Low-Frequency Self-Reflection (4 hours)
            if time.time() - last_reflection > 14400:
                logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] Analyzing MT5 Trade History...")
                perf = get_recent_performance(days=3)
                
                reflection = generate_reflection(perf)
                save_reflection(reflection, perf)
                
                if perf:
                    logger.info(f"  Win Rate: {perf['win_rate']}% | PnL: ${perf['total_profit']}")
                    if perf['worst_symbol']:
                        logger.info(f"  Weakness Identified: {perf['worst_symbol']}")
                    logger.info(f"  Coach Advice: {reflection}")
                    post_to_chat(f"Coach Reflection: {reflection}")
                else:
                    logger.info("  No recent trades. Monitoring...")
                    
                last_reflection = time.time()

            # Fast sleep for instant UI polling
            time.sleep(15) 
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            logger.error(f"Performance Tracker Error: {e}")
            time.sleep(60)

    mt5.shutdown()

if __name__ == "__main__":
    run()