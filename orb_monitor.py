"""
ORB Real-Time Monitor for XAUUSD
=================================
Monitors XAUUSD on 5-minute timeframe
Waits for London session open
Calculates Opening Range
Detects breakouts with major structures and seasonal liquidity
"""

import MetaTrader5 as mt5
import json
import time
import os
from datetime import datetime, timedelta, timezone
from structures import StructureDetector
from strategies.orb_strategy import ORBStrategy

# Initialize
mt5.initialize()

# Load config
from config import LOT_SIZE

# Initialize components
structure_detector = StructureDetector()
orb_strategy = ORBStrategy()

# Session times (GMT)
LONDON_OPEN_GMT = 8
LONDON_CLOSE_GMT = 17
ORB_MINUTES = 30  # Opening range period

# File paths
SIGNAL_FILE = "latest_signal.json"
RISK_DECISION_FILE = "risk_decision.json"
SESSION_FILE = "session_data.json"
CHAT_LOG = "chat_log.json"

def post_to_chat(message):
    """Post message to chat log"""
    try:
        with open(CHAT_LOG, "r") as f:
            chat = json.load(f)
    except:
        chat = []
    
    chat.append({
        "agent": "ORBMonitor",
        "message": message,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    
    with open(CHAT_LOG, "w") as f:
        json.dump(chat[-50:], f, indent=2)

def save_signal(signal_data):
    """Save signal to file"""
    with open(SIGNAL_FILE, "w") as f:
        json.dump(signal_data, f, indent=2)

def save_risk_decision(decision):
    """Save risk decision to file - DEPRECATED: Use risk_agent.py instead."""
    pass  # Disabled: All risk decisions must go through risk_agent.py pipeline

def update_session_data(session_info):
    """Update session data file"""
    with open(SESSION_FILE, "w") as f:
        json.dump(session_info, f, indent=2)

def get_current_gmt_hour():
    """Get current GMT hour"""
    return datetime.now(timezone.utc).hour

def get_current_gmt_time():
    """Get current GMT time"""
    return datetime.now(timezone.utc)

def calculate_orb(symbol, session_start_time):
    """Calculate Opening Range for the session"""
    now = datetime.now(timezone.utc)
    
    # Get 5-minute candles from session start to now
    from_time = session_start_time.replace(tzinfo=None)
    to_time = now.replace(tzinfo=None)
    
    rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M5, from_time, to_time)
    
    if rates is None or len(rates) < 2:
        return None, None
    
    # Filter candles within ORB period (first 30 min)
    orb_end = session_start_time + timedelta(minutes=ORB_MINUTES)
    orb_candles = []
    
    for rate in rates:
        candle_time = datetime.fromtimestamp(rate['time'])
        if session_start_time.replace(tzinfo=None) <= candle_time <= orb_end.replace(tzinfo=None):
            orb_candles.append(rate)
    
    if not orb_candles:
        return None, None
    
    # Calculate ORB high and low
    orb_high = max(c['high'] for c in orb_candles)
    orb_low = min(c['low'] for c in orb_candles)
    
    return orb_high, orb_low

def check_seasonal_context():
    """Check seasonal liquidity context"""
    now = datetime.now()
    month = now.month
    
    # September = strongest month for gold
    if month == 9:
        return {
            "season": "BULLISH",
            "strength": "STRONG",
            "reason": "September = Gold's strongest month (+2.1% avg, 64% win rate)",
            "demand_driver": "Indian festival season (Dhanteras, Diwali)"
        }
    elif month in [1, 11]:  # January, November
        return {
            "season": "BULLISH",
            "strength": "MODERATE",
            "reason": f"Month {month} historically bullish for gold",
            "demand_driver": "Chinese New Year / Year-end positioning"
        }
    elif month in [3, 4, 6]:  # March, April, June
        return {
            "season": "BEARISH",
            "strength": "WEAK",
            "reason": f"Month {month} historically weak for gold",
            "demand_driver": "Tax selling / Summer doldrums"
        }
    else:
        return {
            "season": "NEUTRAL",
            "strength": "NEUTRAL",
            "reason": "No strong seasonal bias",
            "demand_driver": "N/A"
        }

def run_orb_monitor():
    """Main ORB monitoring loop"""
    print("=" * 60)
    print("ORB REAL-TIME MONITOR - XAUUSD 5min")
    print("=" * 60)
    print()
    
    # Get account info
    acct = mt5.account_info()
    print(f"Account: {acct.login} | Balance: ${acct.balance:.2f}")
    print()
    
    # Get XAUUSD info
    xau_info = mt5.symbol_info("XAUUSD")
    print(f"XAUUSD: Bid={xau_info.bid} Ask={xau_info.ask} Spread={xau_info.spread}")
    print()
    
    # Seasonal context
    seasonal = check_seasonal_context()
    print("=== SEASONAL LIQUIDITY CONTEXT ===")
    print(f"Season: {seasonal['season']} ({seasonal['strength']})")
    print(f"Reason: {seasonal['reason']}")
    print(f"Demand Driver: {seasonal['demand_driver']}")
    print()
    
    # Major structures
    print("=== MAJOR STRUCTURES ===")
    structures = structure_detector.detect_all("XAUUSD", xau_info.bid, datetime.now())
    for s in structures[:10]:
        dist = abs(s.level - xau_info.bid)
        print(f"  {s.source.upper():<12} {s.structure_type.upper():<12} {s.level:.2f} (dist: {dist:.2f})")
    print()
    
    # Session tracking
    london_open = None
    orb_high = None
    orb_low = None
    orb_calculated = False
    last_signal_time = None
    
    print("=== MONITORING STARTED ===")
    print("Waiting for London session open (08:00 GMT)...")
    print("ORB will be calculated from first 30 minutes of session")
    print()
    
    post_to_chat("ORB Monitor started - waiting for London open")
    
    while True:
        try:
            now = datetime.now(timezone.utc)
            current_hour = now.hour
            current_minute = now.minute
            
            # Get fresh XAUUSD price
            xau_info = mt5.symbol_info("XAUUSD")
            current_price = xau_info.bid
            
            # Detect structures
            structures = structure_detector.detect_all("XAUUSD", current_price, datetime.now())
            
            # Check if we're in London session
            if LONDON_OPEN_GMT <= current_hour < LONDON_CLOSE_GMT:
                # London session is active
                
                # Check if this is the first candle of London session
                if london_open is None:
                    london_open = now.replace(hour=LONDON_OPEN_GMT, minute=0, second=0, microsecond=0)
                    print(f"\n[INFO] London session opened at {london_open.strftime('%H:%M:%S')} GMT")
                    print(f"[INFO] ORB period: first {ORB_MINUTES} minutes")
                    post_to_chat(f"London session opened - ORB period started")
                
                # Calculate ORB after 30 minutes
                if not orb_calculated and (now - london_open).total_seconds() >= ORB_MINUTES * 60:
                    orb_high, orb_low = calculate_orb("XAUUSD", london_open)
                    if orb_high and orb_low:
                        orb_calculated = True
                        orb_mid = (orb_high + orb_low) / 2
                        orb_range = orb_high - orb_low
                        
                        print(f"\n=== ORB CALCULATED ===")
                        print(f"ORB High: {orb_high:.2f}")
                        print(f"ORB Low: {orb_low:.2f}")
                        print(f"ORB Mid: {orb_mid:.2f}")
                        print(f"ORB Range: {orb_range:.2f} ({orb_range/0.01:.0f} pips)")
                        print()
                        
                        post_to_chat(f"ORB calculated: High={orb_high:.2f}, Low={orb_low:.2f}, Range={orb_range:.2f}")
                
                # Check for breakout if ORB is calculated
                if orb_calculated:
                    # Check for BUY breakout
                    if current_price > orb_high + 5:  # 5 pip buffer
                        # Find nearest resistance
                        resistance_above = [s for s in structures if s.level > current_price and s.structure_type == 'resistance']
                        
                        # Calculate SL/TP
                        stop_loss = orb_low - 10  # Below ORB low + buffer
                        take_profit = current_price + (orb_high - orb_low) * 2  # 2x ORB range
                        
                        # Check if resistance is too close
                        if resistance_above:
                            nearest_res = resistance_above[0].level
                            if (nearest_res - current_price) < (orb_high - orb_low):
                                print(f"[SKIP] Resistance at {nearest_res:.2f} too close for BUY")
                            else:
                                # Generate BUY signal
                                signal = {
                                    "symbol": "XAUUSD",
                                    "signal": "BUY",
                                    "confidence": 75,
                                    "entry": current_price,
                                    "stop_loss": round(stop_loss, 2),
                                    "take_profit": round(take_profit, 2),
                                    "reason": f"ORB breakout BUY: {current_price:.2f} > {orb_high:.2f} (ORB High)",
                                    "orb_range": {"high": orb_high, "low": orb_low},
                                    "burst_count": 1,
                                    "strategy": "orb_breakout",
                                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                }
                                
                                # Check if signal is different from last
                                if last_signal_time != signal["time"]:
                                    print(f"\n[SIGNAL] BUY XAUUSD @ {current_price:.2f}")
                                    print(f"  SL: {stop_loss:.2f} | TP: {take_profit:.2f}")
                                    print(f"  Reason: ORB breakout above {orb_high:.2f}")
                                    print()
                                    
                                    save_signal(signal)

                                    post_to_chat(f"BUY SIGNAL: XAUUSD @ {current_price:.2f}, SL={stop_loss:.2f}, TP={take_profit:.2f}")
                                    last_signal_time = signal["time"]
                    
                    # Check for SELL breakout
                    elif current_price < orb_low - 5:  # 5 pip buffer
                        # Find nearest support
                        support_below = [s for s in structures if s.level < current_price and s.structure_type == 'support']
                        
                        # Calculate SL/TP
                        stop_loss = orb_high + 10  # Above ORB high + buffer
                        take_profit = current_price - (orb_high - orb_low) * 2  # 2x ORB range
                        
                        # Check if support is too close
                        if support_below:
                            nearest_sup = support_below[0].level
                            if (current_price - nearest_sup) < (orb_high - orb_low):
                                print(f"[SKIP] Support at {nearest_sup:.2f} too close for SELL")
                            else:
                                # Generate SELL signal
                                signal = {
                                    "symbol": "XAUUSD",
                                    "signal": "SELL",
                                    "confidence": 75,
                                    "entry": current_price,
                                    "stop_loss": round(stop_loss, 2),
                                    "take_profit": round(take_profit, 2),
                                    "reason": f"ORB breakout SELL: {current_price:.2f} < {orb_low:.2f} (ORB Low)",
                                    "orb_range": {"high": orb_high, "low": orb_low},
                                    "burst_count": 1,
                                    "strategy": "orb_breakout",
                                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                }
                                
                                # Check if signal is different from last
                                if last_signal_time != signal["time"]:
                                    print(f"\n[SIGNAL] SELL XAUUSD @ {current_price:.2f}")
                                    print(f"  SL: {stop_loss:.2f} | TP: {take_profit:.2f}")
                                    print(f"  Reason: ORB breakout below {orb_low:.2f}")
                                    print()
                                    
                                    save_signal(signal)

                                    post_to_chat(f"SELL SIGNAL: XAUUSD @ {current_price:.2f}, SL={stop_loss:.2f}, TP={take_profit:.2f}")
                                    last_signal_time = signal["time"]
                
                # Print status every minute
                if current_minute % 1 == 0:
                    print(f"\r[STATUS] {now.strftime('%H:%M:%S')} | XAUUSD: {current_price:.2f} | ", end="")
                    if orb_calculated:
                        print(f"ORB: {orb_low:.2f}-{orb_high:.2f} | ", end="")
                    else:
                        elapsed = (now - london_open).total_seconds() / 60 if london_open else 0
                        print(f"ORB waiting: {elapsed:.0f}/{ORB_MINUTES}min | ", end="")
            
            else:
                # Outside London session
                if london_open is not None:
                    print(f"\n[INFO] London session closed")
                    post_to_chat("London session closed - ORB monitor pausing")
                    london_open = None
                    orb_high = None
                    orb_low = None
                    orb_calculated = False
                
                if current_hour < LONDON_OPEN_GMT:
                    # Calculate time until London opens
                    minutes_until = (LONDON_OPEN_GMT - current_hour) * 60 - current_minute
                    hours_until = minutes_until // 60
                    mins_until = minutes_until % 60
                    print(f"\r[NEXT] London opens in {hours_until}h {mins_until}m | XAUUSD: {current_price:.2f} | ", end="")
            
            # Sleep for 5 seconds
            time.sleep(5)
            
        except KeyboardInterrupt:
            print("\n\n[STOP] ORB Monitor stopped by user")
            post_to_chat("ORB Monitor stopped by user")
            break
        except Exception as e:
            print(f"\n[ERROR] {e}")
            time.sleep(10)

if __name__ == "__main__":
    try:
        run_orb_monitor()
    finally:
        mt5.shutdown()
