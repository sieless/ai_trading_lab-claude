# ============================================
# SESSION MANAGER - UPDATED
# Uses correct Deriv MT5 symbol names
# ============================================

from datetime import datetime, timezone
import MetaTrader5 as mt5
import json
from filelock import FileLock

# Phase 5: Confidence Optimizer Integration
try:
    from confidence_optimizer import get_effective_confidence, get_session_avoid_list
    CONFIDENCE_OPT_AVAILABLE = True
except ImportError:
    CONFIDENCE_OPT_AVAILABLE = False
    def get_effective_confidence(session, symbol, base_confidence=None):
        return base_confidence.get(session, 70) if base_confidence else 70
    def get_session_avoid_list():
        return []


SESSIONS = {
    "SYDNEY":   {"open": 21, "close": 6,  "next_day": True},
    "TOKYO":    {"open": 0,  "close": 9,  "next_day": False},
    "LONDON":   {"open": 8,  "close": 17, "next_day": False},
    "NEW_YORK": {"open": 13, "close": 22, "next_day": False},
}

# Best symbols per session
SESSION_SYMBOLS = {
    "SYDNEY": [
        "AUDUSD", "NZDUSD", "USDCAD",
        "Volatility 50 Index"
    ],
    "TOKYO": [
        "USDJPY", "AUDUSD", "EURJPY",
        "Volatility 50 Index"
    ],
    "LONDON": [
        "XAUUSD"
    ],
    "NEW_YORK": [
        "XAUUSD"
    ],
    "LONDON_NEWYORK": [
        "XAUUSD"
    ],
    "WEEKEND": [
        "Volatility 50 Index",
        "Volatility 25 Index",
        "Boom 500 Index",
        "Crash 500 Index",
    ],
}

# Phase 5: Per-symbol TP/SL overrides (based on volatility characteristics)
SYMBOL_OVERRIDES = {
    "Volatility 75 Index": {"tp_pips": 15, "sl_pips": 10, "min_confidence": 65},
    "Volatility 50 Index": {"tp_pips": 20, "sl_pips": 12, "min_confidence": 65},
    "Volatility 25 Index": {"tp_pips": 25, "sl_pips": 15, "min_confidence": 65},
    "Boom 500 Index":      {"tp_pips": 30, "sl_pips": 20, "min_confidence": 70},
    "Crash 500 Index":     {"tp_pips": 30, "sl_pips": 20, "min_confidence": 70},
    "EURUSD":              {"tp_pips": 10, "sl_pips": 6,  "min_confidence": 60},
    "GBPUSD":              {"tp_pips": 12, "sl_pips": 8,  "min_confidence": 60},
    "USDJPY":              {"tp_pips": 10, "sl_pips": 6,  "min_confidence": 60},
    "XAUUSD":              {"tp_pips": 15, "sl_pips": 10, "min_confidence": 70},
}

SESSION_STRATEGY = {
    "SYDNEY": {
        "mode":           "SWING",
        "timeframe":      "H1",
        "tp_pips":        50,
        "sl_pips":        30,
        "min_confidence": 70,
        "max_trades":     50,
        "lot_multiplier": 0.5,
        "description":    "Sydney session - quiet, conservative swing trades"
    },
    "TOKYO": {
        "mode":           "SWING",
        "timeframe":      "M15",
        "tp_pips":        30,
        "sl_pips":        20,
        "min_confidence": 65,
        "max_trades":     50,
        "lot_multiplier": 0.7,
        "description":    "Tokyo session - medium activity on JPY pairs"
    },
    "LONDON": {
        "mode":           "SCALP",
        "timeframe":      "M5",
        "tp_pips":        15,
        "sl_pips":        10,
        "min_confidence": 70,
        "max_trades":     50,
        "lot_multiplier": 1.0,
        "description":    "London session - ORB scalping on XAUUSD with major structures"
    },
    "NEW_YORK": {
        "mode":           "SCALP",
        "timeframe":      "M5",
        "tp_pips":        15,
        "sl_pips":        10,
        "min_confidence": 70,
        "max_trades":     50,
        "lot_multiplier": 1.0,
        "description":    "New York session - ORB scalping on XAUUSD with major structures"
    },
    "LONDON_NEWYORK": {
        "mode":           "SCALP",
        "timeframe":      "M5",
        "tp_pips":        15,
        "sl_pips":        10,
        "min_confidence": 70,
        "max_trades":     50,
        "lot_multiplier": 1.0,
        "description":    "London+NY overlap - XAUUSD M5 scalp"
    },
    "WEEKEND": {
        "mode":           "SWING",
        "timeframe":      "M15",
        "tp_pips":        100,
        "sl_pips":        60,
        "min_confidence": 65,
        "max_trades":     50,
        "lot_multiplier": 0.8,
        "description":    "Weekend - synthetic indices only, swing trades"
    },
    "CLOSED": {
        "mode":           "HOLD",
        "timeframe":      "H1",
        "tp_pips":        0,
        "sl_pips":        0,
        "min_confidence": 100,
        "max_trades":     0,
        "lot_multiplier": 0,
        "description":    "Market closed - no new trades"
    },
}


def apply_meta_reflection(strategy, session_name):
    try:
        with FileLock("self_reflection.json.lock", timeout=5):
            with open("self_reflection.json", "r") as f:
                reflections = json.load(f)
        
        # If the Meta-Agent has written specific overrides for this session
        if session_name in reflections:
            override = reflections[session_name]
            if "min_confidence" in override:
                strategy["min_confidence"] = override["min_confidence"]
            if "lot_multiplier" in override:
                strategy["lot_multiplier"] = override["lot_multiplier"]
            if "tp_pips" in override:
                strategy["tp_pips"] = override["tp_pips"]
            if "sl_pips" in override:
                strategy["sl_pips"] = override["sl_pips"]
            # Save the actively applied reflection for the dashboard
            strategy["active_reflection"] = override.get("reason", "")
    except:
        strategy["active_reflection"] = "No overrides active"
    
    return strategy

def get_session_info():
    now_utc  = datetime.now(timezone.utc)
    hour_utc = now_utc.hour
    weekday  = now_utc.weekday()

    hour_nairobi = (hour_utc + 3) % 24

    is_weekend       = (weekday == 5) or (weekday == 6 and hour_utc < 21)
    is_friday_night  = (weekday == 4 and hour_utc >= 22)
    is_friday_ny     = (weekday == 4 and hour_utc >= 21 and hour_utc < 22)

    if is_weekend or is_friday_night:
        session_name = "WEEKEND"
    elif is_friday_ny:
        session_name = "NEW_YORK"
    else:
        in_london  = 8  <= hour_utc < 17
        in_newyork = 13 <= hour_utc < 22
        in_tokyo   = 0  <= hour_utc < 9
        in_sydney  = hour_utc >= 21 or hour_utc < 6

        if in_london and in_newyork:
            session_name = "LONDON_NEWYORK"
        elif in_london:
            session_name = "LONDON"
        elif in_newyork:
            session_name = "NEW_YORK"
        elif in_tokyo:
            session_name = "TOKYO"
        elif in_sydney:
            session_name = "SYDNEY"
        else:
            session_name = "CLOSED"

    strategy     = SESSION_STRATEGY.get(
        session_name, SESSION_STRATEGY["CLOSED"]).copy()
    
    # Phase 4: True Autonomous Learning Application
    strategy     = apply_meta_reflection(strategy, session_name)
    
    symbols      = SESSION_SYMBOLS.get(session_name, ["EURUSD"])
    live_symbols = get_live_symbols(symbols)
    primary_symbol = live_symbols[0] if live_symbols else ""

    # Phase 5: Dynamic Confidence Adjustment (self-improving thresholds)
    if CONFIDENCE_OPT_AVAILABLE:
        effective_confidence = get_effective_confidence(
            session_name, 
            primary_symbol,
            {k: v["min_confidence"] for k, v in SESSION_STRATEGY.items() if "min_confidence" in v}
        )
        strategy["min_confidence"] = effective_confidence
    
    # Phase 5: Apply per-symbol TP/SL overrides
    if primary_symbol in SYMBOL_OVERRIDES:
        symbol_override = SYMBOL_OVERRIDES[primary_symbol]
        strategy["tp_pips"] = symbol_override.get("tp_pips", strategy["tp_pips"])
        strategy["sl_pips"] = symbol_override.get("sl_pips", strategy["sl_pips"])
        # Only override min_confidence if not already set by confidence optimizer
        if "min_confidence" not in symbol_override or strategy["min_confidence"] == SESSION_STRATEGY.get(session_name, {}).get("min_confidence", 70):
            strategy["min_confidence"] = symbol_override.get("min_confidence", strategy["min_confidence"])
    
    good_to_trade = (
        session_name not in ["CLOSED"] and
        strategy["mode"] != "HOLD" and
        bool(live_symbols)
    )

    return {
        "session":        session_name,
        "mode":           strategy["mode"],
        "good_to_trade":  good_to_trade,
        "symbols":        live_symbols,
        "primary_symbol": primary_symbol,
        "timeframe":      strategy["timeframe"],
        "tp_pips":        strategy["tp_pips"],
        "sl_pips":        strategy["sl_pips"],
        "min_confidence": strategy["min_confidence"],
        "max_trades":     strategy["max_trades"],
        "lot_multiplier": strategy["lot_multiplier"],
        "description":    strategy["description"],
        "active_reflection": strategy.get("active_reflection", "No overrides active"),
        "utc_hour":       hour_utc,
        "nairobi_hour":   hour_nairobi,
        "nairobi_time":   f"{hour_nairobi:02d}:{now_utc.minute:02d}",
        "updated":        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


def get_live_symbols(symbol_list):
    live = []

    # Check Deriv synthetic data file first
    try:
        with open("deriv_data.json", "r") as f:
            deriv_data  = json.load(f)
        deriv_prices = deriv_data.get("prices", {})
    except:
        deriv_prices = {}

    for symbol in symbol_list:
        # Check synthetic indices in Deriv data
        if symbol in deriv_prices:
            live.append(symbol)
            continue

        # Check MT5 for forex/crypto
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick and tick.ask > 0:
                live.append(symbol)
        except:
            pass

    return live


def save_session_data(session_info):
    try:
        with FileLock("session_data.json.lock", timeout=5):
            with open("session_data.json", "w") as f:
                json.dump(session_info, f, indent=2)
    except:
        pass


def read_session_data():
    try:
        with FileLock("session_data.json.lock", timeout=5):
            with open("session_data.json", "r") as f:
                return json.load(f)
    except:
        return get_session_info()


def get_timeframe_mt5(timeframe_str):
    mapping = {
        "M1":  mt5.TIMEFRAME_M1,
        "M5":  mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1":  mt5.TIMEFRAME_H1,
        "H4":  mt5.TIMEFRAME_H4,
        "D1":  mt5.TIMEFRAME_D1,
    }
    return mapping.get(timeframe_str, mt5.TIMEFRAME_M15)


def get_session_summary():
    info = get_session_info()
    return (
        f"Session: {info['session']} | "
        f"Mode: {info['mode']} | "
        f"Nairobi: {info['nairobi_time']} | "
        f"Symbol: {info['primary_symbol']} | "
        f"Trade: {info['good_to_trade']}"
    )


if __name__ == "__main__":
    mt5.initialize()
    info = get_session_info()
    print("=" * 55)
    print("SESSION MANAGER TEST - UPDATED")
    print("=" * 55)
    print(f"Current Session:  {info['session']}")
    print(f"Mode:             {info['mode']}")
    print(f"Nairobi Time:     {info['nairobi_time']}")
    print(f"Good to Trade:    {info['good_to_trade']}")
    print(f"Primary Symbol:   {info['primary_symbol']}")
    print(f"All Symbols:      {info['symbols']}")
    print(f"Timeframe:        {info['timeframe']}")
    print(f"TP Target:        {info['tp_pips']} pips")
    print(f"SL Target:        {info['sl_pips']} pips")
    print(f"Min Confidence:   {info['min_confidence']}%")
    print(f"Max Trades:       {info['max_trades']}")
    print(f"Lot Multiplier:   {info['lot_multiplier']}x")
    print(f"Description:      {info['description']}")
    print()
    mt5.shutdown()
