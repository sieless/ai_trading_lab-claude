"""
Walk-Forward Validation Script
Runs backtest with historical data to validate strategy performance
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from backtest.engine import BacktestEngine
from backtest.data_pipeline import fetch_price_history
from session_manager import SESSION_STRATEGY, SYMBOL_OVERRIDES

def mean_reversion_strategy(symbol: str, bar: dict, history: pd.DataFrame, params: dict) -> dict:
    """Simple mean reversion strategy for backtesting"""
    if len(history) < 20:
        return {"signal": "HOLD", "entry": 0, "stop_loss": 0, "take_profit": 0}
    
    close = bar["close"]
    sma_20 = history["close"].rolling(20).mean().iloc[-1]
    sma_5 = history["close"].rolling(5).mean().iloc[-1]
    
    # Get symbol-specific parameters
    symbol_params = SYMBOL_OVERRIDES.get(symbol, {})
    tp_pips = params.get("tp_pips", symbol_params.get("tp_pips", 10))
    sl_pips = params.get("sl_pips", symbol_params.get("sl_pips", 6))
    
    # Convert pips to price (simplified)
    pip_value = 0.0001 if "USD" in symbol else 0.01
    tp_price = tp_pips * pip_value
    sl_price = sl_pips * pip_value
    
    # Mean reversion signals
    if close < sma_20 - (sma_20 * 0.002) and sma_5 > sma_20:
        return {
            "signal": "BUY",
            "entry": close,
            "stop_loss": close - sl_price,
            "take_profit": close + tp_price,
            "confidence": 70
        }
    elif close > sma_20 + (sma_20 * 0.002) and sma_5 < sma_20:
        return {
            "signal": "SELL",
            "entry": close,
            "stop_loss": close + sl_price,
            "take_profit": close - tp_price,
            "confidence": 70
        }
    
    return {"signal": "HOLD", "entry": 0, "stop_loss": 0, "take_profit": 0}

def run_walk_forward_validation(symbol="Volatility 75 Index", days=180, timeframe="M15"):
    """Run walk-forward validation on historical data"""
    import MetaTrader5 as mt5
    if not mt5.initialize():
        print("[ERROR] MT5 initialization failed")
        return None
    
    try:
        print(f"[VALIDATION] Fetching {days} days of {symbol} data ({timeframe})...")
        
        df = fetch_price_history(symbol, days=days, timeframe=timeframe)
        if df.empty:
            print(f"[ERROR] No data fetched for {symbol}")
            return None
        
        print(f"[VALIDATION] Got {len(df)} bars from {df['time'].iloc[0]} to {df['time'].iloc[-1]}")
        
        # Run walk-forward with 3-month train, 1-month test
        engine = BacktestEngine(initial_balance=10000.0, commission_pct=0.0001, slippage_bps=0.5)
        results = engine.run_walk_forward(
            symbol=symbol,
            strategy_fn=mean_reversion_strategy,
            df=df,
            train_months=3,
            test_months=1,
            params={"tp_pips": 15, "sl_pips": 10}
        )
        
        if not results:
            print("[ERROR] No walk-forward windows completed")
            return None
        
        # Aggregate results
        total_trades = sum(r["total_trades"] for r in results)
        avg_win_rate = np.mean([r["win_rate"] for r in results if r["total_trades"] > 0])
        total_profit = sum(r["profit"] for r in results)
        avg_sharpe = np.mean([r["sharpe"] for r in results if r["total_trades"] > 0])
        max_drawdown = max(r["max_drawdown"] for r in results)
        
        print(f"\n[RESULTS] Walk-Forward Validation ({len(results)} windows):")
        print(f"  Total Trades: {total_trades}")
        print(f"  Avg Win Rate: {avg_win_rate:.1f}%")
        print(f"  Total Profit: ${total_profit:.2f}")
        print(f"  Avg Sharpe: {avg_sharpe:.3f}")
        print(f"  Max Drawdown: {max_drawdown:.2f}%")
        
        # Detailed window results
        print("\n[WINDOW DETAILS]:")
        for i, r in enumerate(results):
            if r["total_trades"] > 0:
                print(f"  Window {i+1}: trades={r['total_trades']} win_rate={r['win_rate']:.1f}% "
                      f"profit=${r['profit']:.2f} sharpe={r['sharpe']:.3f}")
        
        return {
            "windows": len(results),
            "total_trades": total_trades,
            "avg_win_rate": avg_win_rate,
            "total_profit": total_profit,
            "avg_sharpe": avg_sharpe,
            "max_drawdown": max_drawdown,
            "window_results": results
        }
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    # Test with Volatility 75 Index
    results = run_walk_forward_validation(
        symbol="Volatility 75 Index",
        days=180,
        timeframe="M15"
    )
    
    if results:
        print("\n[SUCCESS] Walk-forward validation completed")
    else:
        print("\n[FAILED] Walk-forward validation failed")