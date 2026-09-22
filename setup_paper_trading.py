"""
Paper Trading Configuration
Sets up the system for safe paper trading on Deriv demo account
"""

import json
import os

WORKING_DIR = r"C:\Users\Administrator\Desktop\ai_trading_lab-claude"

PAPER_TRADING_CONFIG = {
    "mode": "PAPER",
    "account": {
        "type": "demo",
        "broker": "Deriv",
        "initial_balance": 10000.0,
        "currency": "USD"
    },
    "risk": {
        "max_risk_per_trade_pct": 0.5,
        "max_open_trades": 3,
        "max_daily_loss_pct": 2.0,
        "max_drawdown_pct": 5.0
    },
    "symbols": [
        "Volatility 75 Index",
        "Volatility 50 Index",
        "Boom 500 Index",
        "Crash 500 Index",
        "EURUSD",
        "GBPUSD"
    ],
    "sessions": {
        "active": ["LONDON", "NEW_YORK", "TOKYO"],
        "paper_trading_only": True
    },
    "confidence": {
        "optimizer_enabled": True,
        "min_trades_for_adjustment": 10,
        "adjustment_interval_hours": 6
    },
    "notifications": {
        "telegram_enabled": True,
        "notify_on_trade": True,
        "notify_on_error": True,
        "daily_summary": True
    },
    "safety": {
        "require_confirmation": False,
        "max_slippage_pips": 2,
        "spread_limit": 20
    }
}

def save_paper_config():
    """Save paper trading configuration"""
    config_path = os.path.join(WORKING_DIR, "paper_trading_config.json")
    with open(config_path, "w") as f:
        json.dump(PAPER_TRADING_CONFIG, f, indent=2)
    print(f"Paper trading config saved to: {config_path}")
    return config_path

def create_paused_flag():
    """Create paused flag for safe startup"""
    paused_path = os.path.join(WORKING_DIR, "paused.flag")
    with open(paused_path, "w") as f:
        f.write("PAPER_TRADING_STARTUP")
    print(f"Paused flag created at: {paused_path}")
    print("System will start in PAUSED mode for safety")
    print("Use /resume command in Telegram to start trading")

if __name__ == "__main__":
    print("=== Setting up Paper Trading ===")
    print()
    
    save_paper_config()
    create_paused_flag()
    
    print()
    print("=== Setup Complete ===")
    print()
    print("Next steps:")
    print("1. Run: python execution_agent.py")
    print("2. System will start in PAUSED mode")
    print("3. Check Telegram for /status updates")
    print("4. Use /resume to start paper trading")
    print("5. Monitor for 2-4 weeks before considering live")
    print()
    print("Safety features enabled:")
    print("  - Max 0.5% risk per trade")
    print("  - Max 3 open trades")
    print("  - Max 2% daily loss limit")
    print("  - Max 5% drawdown limit")
    print("  - Spread limit: 20 pips")