"""
AGI TRADING LAB — Consolidated Review Version
==============================================
Multi-agent AI trading system for MetaTrader 5 (Deriv broker).
11 concurrent agents: Session, Data, Deriv, News, FearGreed,
Strategy, Risk, Execution, MetaEvaluation, Performance, Notification.

Orchestrated as subprocesses, communicating via JSON files (filelock)
and SQLite WAL-mode database.

See FABLE_REVIEW.md in the parent directory for full architecture review.
"""

# ============================================================
# SECTION 1: CONFIGURATION
# ============================================================
import os

GEMINI_API_KEY      = os.getenv("GEMINI_API_KEY", "")
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "")
DERIV_API_TOKEN     = os.getenv("DERIV_API_TOKEN", "")
NEWS_API_KEY        = os.getenv("NEWS_API_KEY", "")

FOREX_SYMBOLS = ["EURUSD.0", "GBPUSD.0", "USDJPY.0", "XAUUSD.0"]
SYNTHETIC_SYMBOLS = [
    "Volatility 75 Index.0", "Volatility 75 (1s) Index.0",
    "Volatility 50 Index.0", "Volatility 25 Index.0",
    "Boom 500 Index.0", "Crash 500 Index.0",
    "Boom 1000 Index.0", "Crash 1000 Index.0",
]
WEEKEND_SYMBOLS = SYNTHETIC_SYMBOLS[:6]
ALL_SYMBOLS = FOREX_SYMBOLS + SYNTHETIC_SYMBOLS

# Risk defaults
MAX_RISK_PERCENT = 1.0
STOP_LOSS_PERCENT = 2.0
TAKE_PROFIT_PERCENT = 4.0
MAX_OPEN_TRADES = 50
LOT_SIZE = 0.01
ACCOUNT_BALANCE = 10000

# Confidence thresholds
MIN_CONFIDENCE = 75
MIN_CONFIDENCE_SCALP = 70
MIN_CONFIDENCE_SWING = 80

# Session times (UTC)
LONDON_OPEN = 8
LONDON_CLOSE = 17
NEWYORK_OPEN = 13
NEWYORK_CLOSE = 22

# System timing
CHECK_INTERVAL = 60
SCALP_INTERVAL = 30

# Self-learning
MIN_TRADES_BEFORE_ADAPTATION = 20
WIN_RATE_PAUSE_THRESHOLD = 30
ADAPTATION_WINDOW = 50


# ============================================================
# SECTION 2: SESSION MANAGEMENT
# ============================================================
# Maps UTC hour -> session name -> strategy parameters.
# Three modes: SWING (H1 charts, wide stops), SCALP (M5, tight stops),
# AGGRESSIVE_SCALP (M1, max aggression), WEEKEND (synthetics only).
#
# MetaEvaluationAgent can dynamically override min_confidence,
# lot_multiplier, tp_pips, and sl_pips per session via
# self_reflection.json (LLM-driven self-modification).

from datetime import datetime, timezone

SESSION_HOURS = {
    "SYDNEY":   (21, 6, True),   # open, close, next_day
    "TOKYO":    (0, 9, False),
    "LONDON":   (8, 17, False),
    "NEW_YORK": (13, 22, False),
}

SESSION_STRATEGY = {
    "SYDNEY": {
        "mode": "SWING", "timeframe": "H1",
        "tp_pips": 50, "sl_pips": 30,
        "min_confidence": 70, "lot_multiplier": 0.5,
    },
    "TOKYO": {
        "mode": "SWING", "timeframe": "M15",
        "tp_pips": 30, "sl_pips": 20,
        "min_confidence": 65, "lot_multiplier": 0.7,
    },
    "LONDON": {
        "mode": "SCALP", "timeframe": "M5",
        "tp_pips": 8, "sl_pips": 6,
        "min_confidence": 60, "lot_multiplier": 1.0,
    },
    "NEW_YORK": {
        "mode": "SCALP", "timeframe": "M5",
        "tp_pips": 8, "sl_pips": 6,
        "min_confidence": 60, "lot_multiplier": 1.0,
    },
    "LONDON_NEWYORK": {
        "mode": "AGGRESSIVE_SCALP", "timeframe": "M1",
        "tp_pips": 6, "sl_pips": 4,
        "min_confidence": 55, "lot_multiplier": 1.2,
    },
    "WEEKEND": {
        "mode": "SWING", "timeframe": "M15",
        "tp_pips": 100, "sl_pips": 60,
        "min_confidence": 65, "lot_multiplier": 0.8,
    },
    "CLOSED": {
        "mode": "HOLD", "timeframe": "H1",
        "tp_pips": 0, "sl_pips": 0,
        "min_confidence": 100, "lot_multiplier": 0,
    },
}

SESSION_SYMBOLS = {
    "SYDNEY": ["AUDUSD.0", "NZDUSD.0", "USDCAD.0",
               "Volatility 75 Index.0", "Volatility 50 Index.0"],
    "TOKYO": ["USDJPY.0", "AUDUSD.0", "EURJPY.0",
              "Volatility 75 Index.0", "Volatility 50 Index.0"],
    "LONDON": ["EURUSD.0", "GBPUSD.0", "USDCHF.0",
               "Volatility 75 Index.0", "USDJPY.0"],
    "NEW_YORK": ["EURUSD.0", "GBPUSD.0", "USDCAD.0",
                 "Volatility 75 Index.0", "USDJPY.0"],
    "LONDON_NEWYORK": ["EURUSD.0", "GBPUSD.0", "USDJPY.0",
                       "USDCHF.0", "USDCAD.0", "Volatility 75 Index.0"],
    "WEEKEND": ["Volatility 75 Index.0", "Volatility 75 (1s) Index.0",
                "Volatility 50 Index.0", "Volatility 25 Index.0",
                "Boom 500 Index.0", "Crash 500 Index.0"],
}


def detect_session(utc_hour: int, weekday: int) -> str:
    """Map UTC time -> trading session name."""
    if weekday == 5 or (weekday == 6 and utc_hour < 21):
        return "WEEKEND"
    in_london = LONDON_OPEN <= utc_hour < LONDON_CLOSE
    in_newyork = NEWYORK_OPEN <= utc_hour < NEWYORK_CLOSE
    in_tokyo = 0 <= utc_hour < 9
    in_sydney = utc_hour >= 21 or utc_hour < 6
    if in_london and in_newyork:
        return "LONDON_NEWYORK"
    if in_london:
        return "LONDON"
    if in_newyork:
        return "NEW_YORK"
    if in_tokyo:
        return "TOKYO"
    if in_sydney:
        return "SYDNEY"
    return "CLOSED"


def get_session_info():
    """Build current session config, applying any meta-agent overrides."""
    now = datetime.now(timezone.utc)
    session_name = detect_session(now.hour, now.weekday())
    strategy = dict(SESSION_STRATEGY.get(session_name, SESSION_STRATEGY["CLOSED"]))
    # Phase 4: apply MetaEvaluationAgent overrides
    try:
        import json
        with open("self_reflection.json") as f:
            overrides = json.load(f)
        if session_name in overrides:
            for k in ("min_confidence", "lot_multiplier", "tp_pips", "sl_pips"):
                if k in overrides[session_name]:
                    strategy[k] = overrides[session_name][k]
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    symbols = SESSION_SYMBOLS.get(session_name, ["EURUSD.0"])
    return {
        "session": session_name,
        "mode": strategy["mode"],
        "good_to_trade": session_name != "CLOSED" and strategy["mode"] != "HOLD",
        "symbols": symbols,
        "primary_symbol": symbols[0],
        "timeframe": strategy["timeframe"],
        "tp_pips": strategy["tp_pips"],
        "sl_pips": strategy["sl_pips"],
        "min_confidence": strategy["min_confidence"],
        "lot_multiplier": strategy["lot_multiplier"],
        "utc_hour": now.hour,
    }


# ============================================================
# SECTION 3: MARKET DATA & TECHNICAL INDICATORS
# ============================================================
# Uses MetaTrader 5 to fetch OHLCV data, computes:
# - SMA20/50/200, RSI(14), MACD, Bollinger Bands, ATR(14)
# - Macro trend from H4 chart
# - Professional lot sizing via tick value
#
# Key design: uses df.iloc[-2] (last closed candle) not
# df.iloc[-1] (currently forming) for indicator calc.

import pandas as pd
import numpy as np


def get_market_summary(symbol: str, timeframe="M15"):
    """
    Build a technical snapshot for the LLM prompt.
    Returns dict with price, trend, RSI, MACD, BB, ATR,
    close_history (5 candles), and rsi_history.
    """
    import MetaTrader5 as mt5
    tf_map = {"M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5,
              "M15": mt5.TIMEFRAME_M15, "M30": mt5.TIMEFRAME_M30,
              "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
              "D1": mt5.TIMEFRAME_D1}
    tf = tf_map.get(timeframe, mt5.TIMEFRAME_M15)
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, 200)
    if rates is None or len(rates) < 200:
        return None
    df = pd.DataFrame(rates)
    df["ma20"] = df["close"].rolling(20).mean()
    df["ma50"] = df["close"].rolling(50).mean()
    df["ma200"] = df["close"].rolling(200).mean()
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df["rsi"] = 100 - (100 / (1 + rs))
    e1 = df["close"].ewm(span=12).mean()
    e2 = df["close"].ewm(span=26).mean()
    df["macd"] = e1 - e2
    df["macd_signal"] = df["macd"].ewm(span=9).mean()
    df["bb_mid"] = df["close"].rolling(20).mean()
    bb_std = df["close"].rolling(20).std()
    df["bb_upper"] = df["bb_mid"] + 2 * bb_std
    df["bb_lower"] = df["bb_mid"] - 2 * bb_std
    # ATR
    df["tr"] = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift()).abs(),
        (df["low"] - df["close"].shift()).abs(),
    ], axis=1).max(axis=1)
    df["atr"] = df["tr"].rolling(14).mean()
    latest = df.iloc[-2]
    current = df["close"].iloc[-1]
    trend = "UP" if latest["close"] > latest["ma50"] else "DOWN" if latest["close"] < latest["ma50"] else "NEUTRAL"
    bb_pos = "MIDDLE"
    if current > latest["bb_upper"]:
        bb_pos = "ABOVE UPPER"
    elif current < latest["bb_lower"]:
        bb_pos = "BELOW LOWER"
    info = mt5.symbol_info(symbol)
    point = info.point if info else 0.00001
    return {
        "symbol": symbol,
        "current_price": round(current, 5),
        "open": round(latest["open"], 5),
        "high": round(latest["high"], 5),
        "low": round(latest["low"], 5),
        "change_pips": round((current - latest["open"]) / point, 1),
        "trend": trend,
        "atr": round(latest["atr"], 5),
        "ma20": round(latest["ma20"], 5),
        "ma50": round(latest["ma50"], 5),
        "ma200": round(latest["ma200"], 5),
        "rsi": round(latest["rsi"], 1),
        "rsi_condition": ("OVERBOUGHT" if latest["rsi"] > 70
                          else "OVERSOLD" if latest["rsi"] < 30 else "NEUTRAL"),
        "macd": round(latest["macd"], 5),
        "macd_signal": round(latest["macd_signal"], 5),
        "macd_cross": "BULLISH" if latest["macd"] > latest["macd_signal"] else "BEARISH",
        "bb_upper": round(latest["bb_upper"], 5),
        "bb_lower": round(latest["bb_lower"], 5),
        "bb_position": bb_pos,
        "close_history": df["close"].iloc[-6:-1].round(5).tolist(),
        "rsi_history": df["rsi"].iloc[-6:-1].round(1).tolist(),
    }


def calculate_lot_size(symbol: str, entry: float, stop_loss: float,
                       balance: float, risk_pct: float = 1.0) -> float:
    """Professional lot sizing via tick value. Returns 0.01 as fallback."""
    import MetaTrader5 as mt5
    try:
        if entry == 0 or stop_loss == 0:
            return 0.01
        info = mt5.symbol_info(symbol)
        if info is None:
            return 0.01
        risk_amount = balance * (risk_pct / 100.0)
        sl_points = abs(entry - stop_loss) / info.point
        if sl_points == 0 or info.trade_tick_value == 0:
            return 0.01
        lot = risk_amount / (sl_points * info.trade_tick_value)
        lot = max(info.volume_min, min(info.volume_max, lot))
        step = info.volume_step
        return math.floor(lot / step) * step
    except Exception:
        return 0.01


# ============================================================
# SECTION 4: CHAT UTILITY (shared by all agents)
# ============================================================
# All 9 agents that write to chat_log.json implement the same
# 3-step pattern: read, append, write (with filelock).
# This is a prime candidate for extraction to a shared module.

import json
from filelock import FileLock

CHAT_LOG_FILE = "chat_log.json"


def post_to_chat(agent_name: str, message: str):
    lock_path = f"{CHAT_LOG_FILE}.lock"
    try:
        with FileLock(lock_path, timeout=5):
            try:
                with open(CHAT_LOG_FILE) as f:
                    chat = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                chat = []
            chat.append({
                "agent": agent_name,
                "message": message,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })
            with open(CHAT_LOG_FILE, "w") as f:
                json.dump(chat[-50:], f, indent=2)
    except Exception as e:
        print(f"[{agent_name}] Chat error: {e}")


# ============================================================
# SECTION 5: STRATEGY AGENT — LLM-GENERATED SIGNALS
# ============================================================
# Uses Gemini 2.5 Flash with Pydantic structured output.
#
# Dual-engine branching:
# - MACRO-SWING: respects news, structural trends
# - MICRO-SCALP: ignores news, pure momentum/volatility
#
# API Token Bucket: skips LLM inference when RSI is 40-60
# AND trend is NEUTRAL (the "dead zone"), saving API quota.

from pydantic import BaseModel
from google import genai

gemini_client = genai.Client(api_key=GEMINI_API_KEY)


class TradingSignal(BaseModel):
    signal: str       # "BUY" | "SELL" | "HOLD"
    reason: str
    confidence: int   # 0-100
    entry: float
    stop_loss: float
    take_profit: float
    burst_count: int  # 1=normal, >1 = concurrent high-frequency


def build_prompt(summary: dict, session: dict, news_text: str,
                 fear_greed_text: str) -> str:
    """Construct the Gemini prompt with full market context."""
    mode = session.get("mode", "SWING")
    is_synthetic = "Index" in summary["symbol"] or "Boom" in summary["symbol"]
    if mode in ("SCALP", "AGGRESSIVE_SCALP") or is_synthetic:
        news_section = "\nNEWS: [Synthetic/Scalp — Ignoring macro news]"
        engine = f"MICRO-SCALPING engine on {session.get('timeframe','M15')}"
    else:
        news_section = news_text
        engine = f"MACRO-SWING engine on {session.get('timeframe','M15')}"
    return f"""You are a professional trading analyst. Demo research account.
{engine}

Symbol: {summary['symbol']}
Price: {summary['current_price']} Open: {summary['open']}
High: {summary['high']} Low: {summary['low']}
Change: {summary['change_pips']} pips

Trend: {summary['trend']}
MA20: {summary['ma20']} MA50: {summary['ma50']} MA200: {summary['ma200']}
RSI: {summary['rsi']} ({summary['rsi_condition']})
MACD: {summary['macd']} Signal: {summary['macd_signal']} ({summary['macd_cross']})
Bollinger: {summary['bb_position']} Upper: {summary['bb_upper']} Lower: {summary['bb_lower']}
ATR: {summary['atr']}
Candle Closes: {" -> ".join(map(str, summary.get('close_history',[])))}
{news_section}
{fear_greed_text}
Session: {session.get('session','?')} Mode: {mode}
TP: {session.get('tp_pips',30)} SL: {session.get('sl_pips',20)}

RULES:
- HIGH/EXTREME news impact + MACRO-SWING => HOLD
- Stop loss must be >= 0.2% from entry
- burst_count: default 1, up to 100 for high-confidence scalp on synthetics
- Confidence = % of indicators agreeing
Output valid JSON matching the schema."""


def ask_gemini(summary: dict, session: dict,
               news_text: str = "", fear_greed_text: str = "") -> dict | None:
    """Call Gemini 2.5 Flash with structured output. Returns parsed signal."""
    prompt = build_prompt(summary, session, news_text, fear_greed_text)
    try:
        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": TradingSignal,
            },
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"[Strategy] Gemini error: {e}")
        return None


# ============================================================
# SECTION 6: RISK AGENT — SIGNAL VALIDATION
# ============================================================
# Seven sequential checks:
# 1. Signal type (BUY/SELL only)
# 2. Session confidence threshold
# 3. Stop loss minimum distance
# 4. Take profit (risk/reward ratio)
# 5. Trading hours (session manager)
# 6. News safety (skipped for synthetics/scalp)
# 7. Max open trades (with burst adjustment)
#
# Golden Trade: confidence >= 85% => 3x lot multiplier
# (asymmetric risk sizing for high-conviction signals)

def validate_signal(signal: dict, session: dict) -> tuple[bool, str, dict]:
    """
    Run all risk checks. Returns (approved, reason, enriched_decision).
    """
    sig = signal.get("signal", "HOLD").upper()
    conf = signal.get("confidence", 0)
    mode = session.get("mode", "SWING")

    checks = []

    # 1. Signal type
    if sig not in ("BUY", "SELL"):
        return False, f"Signal is {sig}", {}

    # 2. Confidence
    min_conf = session.get("min_confidence", 55)
    if conf < min_conf:
        return False, f"Confidence {conf}% < min {min_conf}%", {}

    # 3. Stop loss distance
    entry = float(signal.get("entry", 0))
    sl = float(signal.get("stop_loss", 0))
    tp = float(signal.get("take_profit", 0))
    if entry == 0 or sl == 0:
        return False, "Entry or stop loss is zero", {}
    sl_dist = abs(entry - sl) / entry * 100
    min_sl = 0.001 if (mode in ("SCALP", "AGGRESSIVE_SCALP")
                       or signal.get("burst_count", 1) > 1) else 0.1
    if sl_dist < min_sl:
        return False, f"SL too close ({sl_dist:.2f}% < {min_sl}%)", {}

    # 4. Take profit
    if tp == 0:
        return False, "TP not set", {}
    tp_dist = abs(tp - entry)
    sl_dist_abs = abs(entry - sl)
    if mode not in ("SCALP", "AGGRESSIVE_SCALP") and tp_dist < sl_dist_abs:
        return False, "TP closer than SL (bad R/R)", {}

    # 5. Session hours
    if not session.get("good_to_trade", True):
        return False, f"Session closed: {session.get('session','?')}", {}

    # 6. News safety (skipped for synthetics/scalp)
    is_synthetic = "Index" in signal.get("symbol", "") or "Boom" in signal.get("symbol", "")
    if not is_synthetic and mode not in ("SCALP", "AGGRESSIVE_SCALP"):
        try:
            with open("news_data.json") as f:
                news = json.load(f)
            if not news.get("impact", {}).get("safe_to_trade", True):
                return False, f"News blocked: {news.get('impact',{}).get('overall_impact','?')}", {}
        except FileNotFoundError:
            pass

    # 7. Open trades limit
    burst = signal.get("burst_count", 1)
    max_trades = session.get("max_trades", 50) if burst == 1 else 150
    try:
        import MetaTrader5 as mt5
        positions = mt5.positions_get()
        open_count = len(positions) if positions else 0
    except Exception:
        open_count = 0
    if open_count >= max_trades:
        return False, f"Max trades ({open_count}/{max_trades})", {}

    # Approved — compute lot size
    multiplier = session.get("lot_multiplier", 1.0)
    if conf >= 85:
        multiplier *= 3.0  # Golden Trade
    lot = calculate_lot_size(signal.get("symbol", "EURUSD.0"),
                             entry, sl, ACCOUNT_BALANCE, MAX_RISK_PERCENT)
    lot = max(0.01, math.floor(lot * multiplier * 100) / 100)

    decision = {
        "approved": True,
        "signal": signal,
        "lot_size": lot,
        "reason": "All checks passed",
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    return True, "Approved", decision


# ============================================================
# SECTION 7: EXECUTION AGENT — MT5 TRADE PLACEMENT
# ============================================================
# Places trades on MetaTrader 5 with:
# - Burst trading (concurrent high-frequency scalps)
# - Stale signal detection (price moved > 0.3% since signal)
# - Filling mode detection (FOK/IOC/RETURN)
# - Watchful Eye: trailing stop management
#
# Key constant: MAX_SAME_DIRECTION_PER_SYMBOL = 2

def place_mt5_trade(signal: dict, lot_size: float) -> tuple[bool, str]:
    """Place a single trade on MT5. Returns (success, message)."""
    import MetaTrader5 as mt5
    symbol = signal.get("symbol", "EURUSD.0")
    direction = signal.get("signal", "HOLD").upper()
    if direction not in ("BUY", "SELL"):
        return False, "Not BUY or SELL"
    sl = float(signal.get("stop_loss", 0))
    tp = float(signal.get("take_profit", 0))
    mt5.symbol_select(symbol, True)
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return False, f"No tick for {symbol}"
    price = tick.ask if direction == "BUY" else tick.bid
    order_type = mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL
    info = mt5.symbol_info(symbol)
    if info is None:
        return False, f"No info for {symbol}"
    point = info.point
    digits = info.digits
    min_dist = max(info.trade_stops_level + 2, 5) * point
    if direction == "BUY":
        if sl > 0 and sl > price - min_dist:
            sl = price - min_dist
        if tp > 0 and tp < price + min_dist:
            tp = price + min_dist
    else:
        if sl > 0 and sl < price + min_dist:
            sl = price + min_dist
        if tp > 0 and tp > price - min_dist:
            tp = price - min_dist
    sl = round(sl, digits) if sl > 0 else 0.0
    tp = round(tp, digits) if tp > 0 else 0.0
    filling = info.filling_mode
    if filling == 1:
        filling = mt5.ORDER_FILLING_FOK
    elif filling == 2:
        filling = mt5.ORDER_FILLING_IOC
    else:
        filling = mt5.ORDER_FILLING_RETURN
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lot_size,
        "type": order_type,
        "price": round(price, digits),
        "sl": sl,
        "tp": tp,
        "deviation": 100,
        "magic": 123456,
        "comment": "AGI Trading Lab",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": filling,
    }
    result = mt5.order_send(request)
    if result is None:
        err = f"Broker timeout: {mt5.last_error()}"
        return False, err
    if result.retcode == mt5.TRADE_RETCODE_DONE:
        return True, f"Order {result.order} placed @ {result.price}"
    return False, f"Code {result.retcode}: {result.comment}"


def manage_trailing_stops():
    """Watchful Eye: trail stops for all open positions."""
    import MetaTrader5 as mt5
    positions = mt5.positions_get()
    if not positions:
        return
    for pos in positions:
        symbol = pos.symbol
        direction = "BUY" if pos.type == 0 else "SELL"
        current = pos.price_current
        info = mt5.symbol_info(symbol)
        if info is None:
            continue
        safe_dist = max(100, info.trade_stops_level + 10) * info.point
        new_sl = pos.sl
        if direction == "BUY":
            potential = current - safe_dist
            if potential > pos.sl:
                new_sl = potential
        else:
            potential = current + safe_dist
            if pos.sl == 0 or potential < pos.sl:
                new_sl = potential
        if new_sl != pos.sl and new_sl > 0:
            req = {
                "action": mt5.TRADE_ACTION_SLTP,
                "position": pos.ticket,
                "sl": new_sl,
                "tp": pos.tp,
            }
            res = mt5.order_send(req)
            if res and res.retcode == mt5.TRADE_RETCODE_DONE:
                print(f"  Trailing {symbol} -> {new_sl}")


# ============================================================
# SECTION 8: META-EVALUATION AGENT (Self-Modification)
# ============================================================
# Phase 4: LLM reads the "Black Box" (SQLite telemetry of
# recent trades + mistakes) and outputs new session overrides.
#
# This is the closest thing to true autonomous learning in the
# system — the AI literally rewrites its own configuration rules
# based on empirical performance data.

from pydantic import BaseModel


class SessionOverride(BaseModel):
    min_confidence: int
    lot_multiplier: float
    tp_pips: int
    sl_pips: int
    reason: str


class MetaReflection(BaseModel):
    SYDNEY: SessionOverride
    TOKYO: SessionOverride
    LONDON: SessionOverride
    NEW_YORK: SessionOverride
    LONDON_NEWYORK: SessionOverride
    WEEKEND: SessionOverride


def run_meta_evaluation():
    """
    Query SQLite telemetry, send to Gemini, save overrides.
    Called every 5 minutes.
    """
    import sqlite3
    conn = sqlite3.connect("agi_state.db", timeout=10)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT symbol, direction, profit, exit_reason "
            "FROM trade_telemetry ORDER BY ticket_id DESC LIMIT 20"
        )
        trades = cursor.fetchall()
        cursor.execute(
            "SELECT agent, error_category, description, correction_applied "
            "FROM execution_mistakes ORDER BY id DESC LIMIT 10"
        )
        mistakes = cursor.fetchall()
    finally:
        conn.close()
    trade_text = "\n".join(
        f"{t[0]} {t[1]} | Profit: {t[2]} | Exit: {t[3]}" for t in trades
    ) or "No trades yet."
    mistake_text = "\n".join(
        f"{m[0]} {m[1]}: {m[2]} -> {m[3]}" for m in mistakes
    ) or "No errors."
    prompt = f"""You are the CRO of an autonomous trading lab.
Adjust session rules based on recent performance.

TRADES:
{trade_text}

ERRORS:
{mistake_text}

Rules:
- Losing in a session => raise min_confidence, lower lot_multiplier
- Profitable => lower min_confidence, raise lot_multiplier
- Many slippage errors => increase sl_pips

Baselines: min_confidence 55-65, lot_multiplier 0.5-1.2,
tp_pips 8-30, sl_pips 4-20.

Output complete JSON for all 6 sessions."""
    try:
        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": MetaReflection,
            },
        )
        overrides = json.loads(response.text)
        with open("self_reflection.json", "w") as f:
            json.dump(overrides, f, indent=4)
        print(f"[MetaEvaluator] Rules updated for {len(overrides)} sessions")
    except Exception as e:
        print(f"[MetaEvaluator] Error: {e}")


# ============================================================
# SECTION 9: PERFORMANCE TRACKER
# ============================================================
# Two loops:
# - Fast (15s): polls MT5 balance, updates daily_summary.json
# - Slow (4hr): analyzes closed trades, generates coach advice
#
# If win rate < 40%: raise confidence threshold by 10%
# If win rate > 70%: strategy is working
# Tracks worst-performing symbol and advises avoidance.

from datetime import datetime, timedelta


def update_daily_summary():
    """Poll MT5 balance and compute daily PnL."""
    import MetaTrader5 as mt5
    account = mt5.account_info()
    if account is None:
        return
    now = datetime.now()
    start = datetime(now.year, now.month, now.day)
    deals = mt5.history_deals_get(start, now)
    profit_today = sum(d.profit for d in (deals or [])
                       if d.entry == mt5.DEAL_ENTRY_OUT)
    target_pct = 50  # Month 1 target
    target_profit = 10000 * (target_pct / 100)
    total_profit = account.balance - 10000
    progress = round((total_profit / target_profit) * 100, 1) if target_profit > 0 else 0
    summary = {
        "date": now.strftime("%Y-%m-%d"),
        "current_balance": account.balance,
        "profit_today": round(profit_today, 2),
        "progress_percent": progress,
        "target_hit": total_profit >= target_profit,
    }
    os.makedirs("logs", exist_ok=True)
    with open("logs/daily_summary.json", "w") as f:
        json.dump(summary, f, indent=2)


def analyze_performance():
    """Deep analysis of recent 3-day trade history."""
    import MetaTrader5 as mt5
    from_date = datetime.now() - timedelta(days=3)
    deals = mt5.history_deals_get(from_date, datetime.now())
    if not deals:
        return None
    trades = [d for d in deals
              if d.type in (mt5.DEAL_TYPE_BUY, mt5.DEAL_TYPE_SELL)
              and d.entry == mt5.DEAL_ENTRY_OUT]
    if not trades:
        return None
    wins = [t for t in trades if t.profit > 0]
    win_rate = (len(wins) / len(trades)) * 100
    sym_stats = {}
    for t in trades:
        s = sym_stats.setdefault(t.symbol, {"trades": 0, "wins": 0, "profit": 0.0})
        s["trades"] += 1
        s["profit"] += t.profit
        if t.profit > 0:
            s["wins"] += 1
    worst = min(sym_stats, key=lambda s: sym_stats[s]["profit"])
    return {
        "total_trades": len(trades),
        "win_rate": round(win_rate, 2),
        "total_profit": round(sum(t.profit for t in trades), 2),
        "worst_symbol": worst,
        "symbol_stats": sym_stats,
    }


# ============================================================
# SECTION 10: NOTIFICATION AGENT (Telegram)
# ============================================================
# Sends formatted HTML messages for:
# - Trade approvals
# - Rejected signals (confidence >= 55 only)
# - Daily target hit
#
# Uses Telegram Bot API. No filelock on chat read
# (notable inconsistency with other agents).

import requests


def send_telegram(text: str) -> bool:
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        resp = requests.post(url, data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
        }, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print(f"[Telegram] Error: {e}")
        return False


def notify_trade(decision: dict):
    signal = decision.get("signal", {})
    perf = {}
    try:
        with open("logs/daily_summary.json") as f:
            perf = json.load(f)
    except FileNotFoundError:
        pass
    bal = perf.get("current_balance", 0)
    msg = (
        f"<b>AGI TRADING LAB</b>\n\n"
        f"<b>{'APPROVED' if decision['approved'] else 'REJECTED'}</b>\n\n"
        f"Symbol: {signal.get('symbol','?')}\n"
        f"Signal: {signal.get('signal','?')}\n"
        f"Entry: {signal.get('entry','?')}\n"
        f"Confidence: {signal.get('confidence',0)}%\n"
        f"Reason: {decision.get('reason','?')}\n"
        f"Balance: ${bal:,.2f}\n"
        f"<i>Demo account</i>"
    )
    send_telegram(msg)


# ============================================================
# SECTION 11: ORCHESTRATOR
# ============================================================
# Launches all agents as subprocesses. Polls their JSON outputs
# and renders a live TUI dashboard every 15 seconds.
#
# Notable gaps:
# - No process health-check heartbeat
# - os.system("cls") clears all output between refreshes
# - No graceful OOM or crash recovery


def build_dashboard(session: dict, decisions: list) -> str:
    """Render a text dashboard from current agent outputs."""
    lines = [
        "",
        "=" * 70,
        f"   AGI TRADING LAB — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 70,
        "",
        f"  Session: {session.get('session','?')}  Mode: {session.get('mode','?')}",
        f"  Symbol:  {session.get('primary_symbol','?')}  TF: {session.get('timeframe','?')}",
        f"  Good to Trade: {session.get('good_to_trade',False)}",
        f"  Min Conf: {session.get('min_confidence',55)}%  Lot x{session.get('lot_multiplier',1.0)}",
        "",
        "-" * 70,
        "[ RECENT DECISIONS ]",
        "-" * 70,
    ]
    for d in decisions[-5:]:
        sig = d.get("signal", {})
        status = "OK" if d.get("approved") else "!!"
        lines.append(
            f"  [{status}] {sig.get('signal','?'):5} {sig.get('symbol','?'):20} "
            f"Conf: {sig.get('confidence',0)}%  Lot: {d.get('lot_size',0)}"
        )
    lines.extend(["", "=" * 70, ""])
    return "\n".join(lines)


# ============================================================
# SECTION 12: MAIN ENTRY POINTS
# ============================================================

def run_strategy_agent():
    """Standalone strategy agent loop."""
    import MetaTrader5 as mt5
    mt5.initialize()
    print("[StrategyAgent] Started")
    while True:
        try:
            session = get_session_info()
            if not session["good_to_trade"]:
                time.sleep(60)
                continue
            symbol = session["primary_symbol"]
            summary = get_market_summary(symbol, session.get("timeframe", "M15"))
            if summary is None:
                time.sleep(30)
                continue
            rsi = summary.get("rsi", 50)
            trend = summary.get("trend", "NEUTRAL")
            is_synthetic = "Index" in symbol
            if 40 < rsi < 60 and trend == "NEUTRAL" and not is_synthetic:
                print(f"  [{datetime.now().strftime('%H:%M:%S')}] Dead zone — skipping LLM")
                time.sleep(30)
                continue
            signal = ask_gemini(summary, session)
            if signal:
                signal["symbol"] = symbol
                approved, reason, decision = validate_signal(signal, session)
                if approved:
                    with open("risk_decision.json", "w") as f:
                        json.dump(decision, f, indent=2)
                    print(f"  APPROVED {signal['signal']} {symbol} @ {signal['entry']}")
                    place_mt5_trade(signal, decision["lot_size"])
                else:
                    print(f"  REJECTED: {reason}")
                post_to_chat("StrategyAgent",
                             f"{'APPROVED' if approved else 'REJECTED'}: "
                             f"{signal['signal']} {symbol}")
            time.sleep(60)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[Strategy] Error: {e}")
            time.sleep(15)
    mt5.shutdown()


def run_meta_agent():
    """Standalone meta-evaluation agent loop."""
    print("[MetaEvaluator] Started")
    while True:
        try:
            run_meta_evaluation()
            time.sleep(300)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[Meta] Error: {e}")
            time.sleep(60)


def run_notification_agent():
    """Standalone notification agent loop."""
    print("[NotificationAgent] Started")
    time.sleep(20)  # Wait for other agents
    last_decision = None
    while True:
        try:
            with open("risk_decision.json") as f:
                decision = json.load(f)
            dt = decision.get("time", "")
            if dt != last_decision:
                last_decision = dt
                notify_trade(decision)
            time.sleep(10)
        except (FileNotFoundError, json.JSONDecodeError):
            time.sleep(10)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[Notify] Error: {e}")
            time.sleep(10)


if __name__ == "__main__":
    import sys
    agent = sys.argv[1] if len(sys.argv) > 1 else "all"
    if agent == "strategy":
        run_strategy_agent()
    elif agent == "meta":
        run_meta_agent()
    elif agent == "notify":
        run_notification_agent()
    else:
        print(__doc__)
