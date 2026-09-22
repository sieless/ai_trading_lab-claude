# ============================================
# MARKET UTILITIES - PHASE 2 & 3
# Features: Multi-Timeframe (MTF), Time-Series History,
# ATR Volatility, and Dynamic Lot Sizing
# ============================================

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime
from config import WEEKEND_SYMBOLS, SYNTHETIC_SYMBOLS
from logging_setup import setup_logger

logger = setup_logger("MarketUtils")

def is_good_time_to_trade(symbol):
    """Checks if current time is within safe trading hours and days."""
    now = datetime.utcnow()
    day = now.weekday()
    hour = now.hour

    # Crypto and Synthetics trade 24/7
    if symbol in WEEKEND_SYMBOLS or symbol in SYNTHETIC_SYMBOLS:
        return True, "24/7 Asset"

    # Forex Weekend Check
    if day >= 5:  # 5 = Saturday, 6 = Sunday
        return False, "Forex market closed on weekends"

    # Midnight Rollover Check (Widest spreads usually 21:00 - 01:00 UTC)
    if hour >= 21 or hour < 1:
        return False, "Midnight rollover - High spreads expected"

    return True, "Market open and liquid"

def calculate_lot_size(symbol, entry_price, stop_loss_price, balance, risk_percent=1.0):
    """
    Dynamically calculates lot size based on exact Stop Loss distance.
    Uses MT5 Tick Value for professional institutional sizing.
    """
    try:
        if entry_price == 0 or stop_loss_price == 0:
            return 0.01

        info = mt5.symbol_info(symbol)
        if info is None: return 0.01

        # Risk amount in account currency
        risk_amount = balance * (risk_percent / 100.0)

        # Distance in absolute price
        price_distance = abs(entry_price - stop_loss_price)
        
        # Convert price distance to points
        points_distance = price_distance / info.point

        # Calculate lot size: Risk / (Points * TickValue)
        tick_value = info.trade_tick_value
        if points_distance == 0 or tick_value == 0:
            return 0.01

        lot_size = risk_amount / (points_distance * tick_value)
        
        # Clamp to broker limits
        lot_size = max(info.volume_min, min(info.volume_max, lot_size))
        
        # Floor to step (never round up - prevents overexposure)
        step = info.volume_step
        import math
        lot_size = math.floor(lot_size / step) * step

        return float(lot_size)
    except Exception as e:
        logger.error(f"Error calculating lot size: {e}")
        return 0.01

def get_macro_trend(symbol):
    """Fetches H4 timeframe to determine the macro trend direction."""
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H4, 0, 55)
    if rates is None or len(rates) < 55:
        return "UNKNOWN"
        
    df = pd.DataFrame(rates)
    ma50 = df['close'].rolling(window=50).mean().iloc[-1]
    current_close = df['close'].iloc[-1]
    
    if current_close > ma50 * 1.001: return "STRONG UP"
    elif current_close > ma50:       return "UP"
    elif current_close < ma50 * 0.999: return "STRONG DOWN"
    elif current_close < ma50:       return "DOWN"
    return "NEUTRAL"

def get_market_summary(symbol, timeframe=mt5.TIMEFRAME_M15):
    """
    Builds a comprehensive technical snapshot including Time-Series 
    history and Average True Range (ATR) for the AI.
    """
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, 200)
    if rates is None or len(rates) < 200:
        return None

    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')

    # Basic Moving Averages
    df['ma20'] = df['close'].rolling(window=20).mean()
    df['ma50'] = df['close'].rolling(window=50).mean()
    df['ma200'] = df['close'].rolling(window=200).mean()

    # RSI (Relative Strength Index)
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))

    # MACD
    exp1 = df['close'].ewm(span=12, adjust=False).mean()
    exp2 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd'] = exp1 - exp2
    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()

    # Bollinger Bands
    df['bb_mid'] = df['close'].rolling(window=20).mean()
    std = df['close'].rolling(window=20).std()
    df['bb_upper'] = df['bb_mid'] + (2 * std)
    df['bb_lower'] = df['bb_mid'] - (2 * std)

    # ATR (Average True Range)
    df['high_low'] = df['high'] - df['low']
    df['high_close'] = np.abs(df['high'] - df['close'].shift())
    df['low_close'] = np.abs(df['low'] - df['close'].shift())
    df['tr'] = df[['high_low', 'high_close', 'low_close']].max(axis=1)
    df['atr'] = df['tr'].rolling(14).mean()

    # Get latest complete row (index -2 usually represents last closed candle, -1 is currently forming)
    latest = df.iloc[-2]
    current_price = df['close'].iloc[-1]

    # Time-Series Extraction (Last 5 closed candles for AI momentum tracking)
    close_history = df['close'].iloc[-6:-1].round(5).tolist()
    rsi_history   = df['rsi'].iloc[-6:-1].round(1).tolist()
    
    # Determine local trend
    trend = "NEUTRAL"
    if latest['close'] > latest['ma50']: trend = "UP"
    if latest['close'] < latest['ma50']: trend = "DOWN"

    # Determine BB Position
    bb_pos = "MIDDLE"
    if current_price > latest['bb_upper']: bb_pos = "OVER EXTENDED (Above Upper)"
    elif current_price < latest['bb_lower']: bb_pos = "OVER EXTENDED (Below Lower)"

    # Get Macro Trend (H4)
    macro_trend = get_macro_trend(symbol)

    info = mt5.symbol_info(symbol)
    point = info.point if info else 0.00001

    return {
        "symbol":        symbol,
        "current_price": round(current_price, 5),
        "open":          round(latest['open'], 5),
        "high":          round(latest['high'], 5),
        "low":           round(latest['low'], 5),
        "change_pips":   round((current_price - latest['open']) / point, 1),
        
        "macro_trend":   macro_trend,
        "trend":         trend,
        "atr":           round(latest['atr'], 5),
        
        "ma20":          round(latest['ma20'], 5),
        "ma50":          round(latest['ma50'], 5),
        "ma200":         round(latest['ma200'], 5),
        
        "rsi":           round(latest['rsi'], 1),
        "rsi_condition": "OVERBOUGHT" if latest['rsi'] > 70 else "OVERSOLD" if latest['rsi'] < 30 else "NEUTRAL",
        
        "macd":          round(latest['macd'], 5),
        "macd_signal":   round(latest['macd_signal'], 5),
        "macd_cross":    "BULLISH" if latest['macd'] > latest['macd_signal'] else "BEARISH",
        
        "bb_upper":      round(latest['bb_upper'], 5),
        "bb_lower":      round(latest['bb_lower'], 5),
        "bb_position":   bb_pos,
        
        "close_history": close_history,
        "rsi_history":   rsi_history
    }