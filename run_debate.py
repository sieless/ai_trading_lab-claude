#!/usr/bin/env python
"""
Debate CLI — Standalone test of the multi-agent debate pipeline
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from debate_graph import run_debate
from state_manager import init_db
from config import MAX_OPEN_TRADES

# Mock market data for testing
mock_summary = {
    "symbol": "EURUSD",
    "current_price": 1.0850,
    "open": 1.0845,
    "high": 1.0860,
    "low": 1.0840,
    "trend": "UP",
    "rsi": 45,
    "macd_cross": "BULLISH",
    "bb_position": "MIDDLE",
    "atr": 0.0008,
    "bb_upper": 1.0870,
    "bb_lower": 1.0830,
}

mock_session = {
    "session": "LONDON_NEWYORK",
    "mode": "SWING",
    "timeframe": "M15",
}

mock_fear_greed = {
    "fear_greed": {"value": 65, "label": "Greed"},
    "interpretation": {"sentiment": "BULLISH", "guidance": "Risk on"}
}

mock_news = {
    "impact": {"overall_impact": "LOW", "safe_to_trade": True, "reason": "No major events"},
    "sentiment": {"sentiment": "NEUTRAL", "score": 55},
    "headlines": []
}

if __name__ == "__main__":
    print("=" * 55)
    print("DEBATE PIPELINE TEST")
    print("=" * 55)
    
    init_db()
    
    result = run_debate(
        summary=mock_summary,
        session_data=mock_session,
        fear_greed=mock_fear_greed,
        news=mock_news,
        open_trades=1,
        max_trades=MAX_OPEN_TRADES
    )
    
    if result:
        print(f"\n[OK] DEBATE APPROVED")
        print(f"   Signal: {result.signal}")
        print(f"   Entry:  {result.entry:.5f}")
        print(f"   SL:     {result.stop_loss:.5f}")
        print(f"   TP:     {result.take_profit:.5f}")
        print(f"   Conf:   {result.confidence}%")
        print(f"   Reason: {result.reason}")
    else:
        print("\n[NO] DEBATE REJECTED - HOLD")
    
    print("\nDone.")