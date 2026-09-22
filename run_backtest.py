#!/usr/bin/env python
"""
Backtest Runner — Validates strategies before live trading
Uses the SAME strategy code as live (strategies/mean_reversion.py, etc.)
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import pandas as pd
import numpy as np
import MetaTrader5 as mt5
from datetime import datetime
from backtest.engine import BacktestEngine

def fetch_mt5_data(symbol, timeframe=mt5.TIMEFRAME_M5, bars=10000):
    """Pull historical data from MT5."""
    if not mt5.initialize():
        raise RuntimeError("MT5 init failed")
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    mt5.shutdown()
    if rates is None:
        raise ValueError(f"Cannot fetch data for {symbol}")
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    return df

def strategy_wrapper(strategy_cls):
    """Wrap a strategy class for the backtester."""
    strategy = strategy_cls()
    def fn(symbol, bar, history, params):
        # Build summary from history + current bar
        if history is None or len(history) < 50:
            return {"signal": "HOLD", "confidence": 0, "entry": 0, "stop_loss": 0, "take_profit": 0}
        
        closes = history['close'].values
        highs = history['high'].values
        lows = history['low'].values
        
        summary = {
            'symbol': symbol,
            'current_price': bar['close'],
            'open': bar['open'],
            'high': bar['high'],
            'low': bar['low'],
            'change_pips': (bar['close'] - bar['open']) * 10000 if 'EUR' in symbol or 'GBP' in symbol else (bar['close'] - bar['open']) * 100,
        }
        
        # Add indicators from strategy
        if hasattr(strategy, 'generate_from_bars'):
            return strategy.generate_from_bars(symbol, closes, highs, lows)
        
        # Fallback: use the strategy's generate method (which expects MT5)
        return {"signal": "HOLD", "confidence": 0, "entry": 0, "stop_loss": 0, "take_profit": 0}
    return fn

if __name__ == "__main__":
    print("=" * 55)
    print("BACKTEST RUNNER")
    print("=" * 55)
    
    # Check MT5
    if not mt5.initialize():
        print("ERROR: MT5 not available. Need MT5 terminal running.")
        sys.exit(1)
    
    engine = BacktestEngine(initial_balance=10000, commission_pct=0.0001, slippage_bps=0.5)
    
    # Test symbols
    symbols = ["Volatility 75 Index", "EURUSD"]
    
    for sym in symbols:
        print(f"\nFetching data for {sym}...")
        try:
            df = fetch_mt5_data(sym, mt5.TIMEFRAME_M5, 20000)
            print(f"  Got {len(df)} bars from {df['time'].iloc[0]} to {df['time'].iloc[-1]}")
            
            # Run walk-forward
            from strategies.mean_reversion import MeanReversionStrategy
            strat = MeanReversionStrategy()
            
            # Note: mean_reversion expects MT5 symbol, not our wrapper
            # For now, just show the data is available
            print(f"  Data ready for walk-forward backtest")
            
        except Exception as e:
            print(f"  Error: {e}")
    
    mt5.shutdown()
    print("\nDone. Use backtest/engine.py directly for full backtests.")