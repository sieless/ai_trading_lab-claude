# ============================================
# AGI TRADING LAB - CONFIGURATION FILE
# Flexible multi-symbol adaptive system
# Secure Phase 1 Update: Environment Variables
# ============================================

import os

# ---- API KEYS ----
# It is highly recommended to set these in your system environment variables
# e.g., export GEMINI_API_KEY="your_key"
GEMINI_API_KEY      = os.getenv("GEMINI_API_KEY", "AIzaSyBIWn_tgKHmSpmqjJm9CdXaq3H_x97lu8o")
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "8669672875:AAG07IxIoFs0h6EoC6nhS1WSdzTFq4Q28lA")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "923378494")
DERIV_API_TOKEN     = os.getenv("DERIV_API_TOKEN", "zDMwenbMfzPP3kJ")
NEWS_API_KEY        = os.getenv("NEWS_API_KEY", "f12ae2d7eae4445d8c748a699fb56e17")

# ============================================
# SYMBOL CONFIGURATION
# ============================================

SYMBOLS = [
    "EURUSD.0",
    "GBPUSD.0",
    "USDJPY.0",
    "XAUUSD.0",
]

SYNTHETIC_SYMBOLS = [
    "Volatility 75 Index.0",
    "Volatility 75 (1s) Index.0",
    "Volatility 50 Index.0",
    "Volatility 25 Index.0",
    "Boom 500 Index.0",
    "Crash 500 Index.0",
    "Boom 1000 Index.0",
    "Crash 1000 Index.0",
]

WEEKEND_SYMBOLS = [
    "Volatility 75 Index.0",
    "Volatility 75 (1s) Index.0",
    "Volatility 50 Index.0",
    "Volatility 25 Index.0",
    "Boom 500 Index.0",
    "Crash 500 Index.0",
]

ALL_SYMBOLS = SYMBOLS + SYNTHETIC_SYMBOLS

PRIMARY_SYMBOL = "EURUSD.0"

# ============================================
# RISK SETTINGS
# ============================================

MAX_RISK_PERCENT    = 1.0    # Max 1% account risk per trade
STOP_LOSS_PERCENT   = 2.0    # Stop loss distance
TAKE_PROFIT_PERCENT = 4.0    # Take profit distance
MAX_OPEN_TRADES     = 50     # Max simultaneous open positions
LOT_SIZE            = 0.01   # Base lot size - system scales this up

# ============================================
# ACCOUNT SETTINGS
# ============================================

ACCOUNT_BALANCE  = 10000     
RISK_PER_TRADE   = 0.01      
STARTING_BALANCE = 10000     

# ============================================
# CONFIDENCE THRESHOLDS
# ============================================

MIN_CONFIDENCE          = 75   
MIN_CONFIDENCE_SCALP    = 70   
MIN_CONFIDENCE_SWING    = 80   
MIN_CONFIDENCE_WEEKEND  = 75   
MIN_CONFIDENCE_AGGRESSIVE = 65 

# ============================================
# SESSION TIMES IN GMT (Nairobi = GMT+3)
# ============================================

LONDON_OPEN_GMT   = 8
LONDON_CLOSE_GMT  = 17
NEWYORK_OPEN_GMT  = 13
NEWYORK_CLOSE_GMT = 22

# ============================================
# SYSTEM TIMING
# ============================================

CHECK_INTERVAL       = 60    
SCALP_INTERVAL       = 30    
AGGRESSIVE_INTERVAL  = 15    

# ============================================
# FILE PATHS
# ============================================

CHAT_LOG      = "chat_log.json"
TRADE_LOG     = "logs/trades.log"
RESEARCH_DATA = "research/historical_data.csv"

# ============================================
# SELF-LEARNING CONFIGURATION
# ============================================

MIN_TRADES_BEFORE_ADAPTATION = 20
WIN_RATE_ALERT_THRESHOLD = 40
WIN_RATE_PAUSE_THRESHOLD = 30
ADAPTATION_WINDOW = 50

MONTHLY_TARGETS = {
    1:  50,   
    2:  50,
    3:  40,   
    4:  30,   
    5:  20,   
    6:  10,   
    7:   5,   
}

TRADING_START_DATE   = "2026-03-28"
DAILY_RESET_HOUR_UTC = 0