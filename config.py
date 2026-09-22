# ============================================
# AGI TRADING LAB - CONFIGURATION FILE v2
# Loads secrets from .env first, then env vars
# Adds NVIDIA API, LIVE_MODE safety flag
# ============================================

import os
import tempfile

# python-dotenv is a soft dependency: it only loads .env into os.environ.
# All values below fall back to real environment variables via os.getenv,
# so the module still imports cleanly if python-dotenv is not installed.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---- API KEYS (loaded from .env or env vars — NEVER hardcode live keys) ----
GEMINI_API_KEY      = os.getenv("GEMINI_API_KEY", "")
NVIDIA_API_KEY      = os.getenv("NVIDIA_API_KEY", os.getenv("NVDIA_API_KEY", ""))
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "")
DERIV_API_TOKEN     = os.getenv("DERIV_API_TOKEN", "")
NEWS_API_KEY        = os.getenv("NEWS_API_KEY", "")

# ---- LIVE MODE SAFETY FLAG ----
# Set to True ONLY when you are ready for real money trading
LIVE_MODE = os.getenv("LIVE_MODE", "false").strip().lower() == "true"

def check_live_mode():
    if LIVE_MODE:
        print("""
        =====================================================
          WARNING: LIVE MODE ACTIVE - REAL MONEY AT RISK
          This system will execute trades on your LIVE account.
          Verify broker connection, symbols, and risk settings.
        =====================================================
        """)
    return LIVE_MODE

# ---- AI MODEL CONFIG ----
AI_PRIMARY_MODEL = "meta/llama-3.1-70b-instruct"
AI_FALLBACK_MODEL = "gemini-2.5-flash"
AI_TEMPERATURE = 0.2
AI_MAX_TOKENS = 1024

# ---- OLLAMA LOCAL LLM (P1) ----
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")

# ---- AI ROUTER (P1) ----
# Primary provider tried first, fallbacks tried in order if primary fails or circuit is open
AI_PRIMARY_PROVIDER = os.getenv("AI_PRIMARY_PROVIDER", "ollama")
AI_FALLBACK_PROVIDERS = os.getenv("AI_FALLBACK_PROVIDERS",
                                  "nvidia,gemini").split(",")

# ---- RATE LIMITING ----
AI_RATE_LIMIT_RPM = 0.8
AI_RATE_LIMIT_CAPACITY = 1
AI_RATE_SAFETY_MARGIN = 0.7
AI_MAX_RETRIES = 3
AI_BACKOFF_MAX_SEC = 60

# ============================================
# SYMBOL CONFIGURATION
# ============================================

SYMBOLS = [
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "XAUUSD",
]

SYNTHETIC_SYMBOLS = [
    "Volatility 75 Index",
    "Volatility 75 (1s) Index",
    "Volatility 50 Index",
    "Volatility 25 Index",
    "Boom 500 Index",
    "Crash 500 Index",
    "Boom 1000 Index",
    "Crash 1000 Index",
]

WEEKEND_SYMBOLS = [
    "Volatility 75 Index",
    "Volatility 75 (1s) Index",
    "Volatility 50 Index",
    "Volatility 25 Index",
    "Boom 500 Index",
    "Crash 500 Index",
]

ALL_SYMBOLS = SYMBOLS + SYNTHETIC_SYMBOLS
PRIMARY_SYMBOL = "EURUSD"

# ============================================
# RISK SETTINGS
# ============================================

MAX_RISK_PERCENT    = 1.0
STOP_LOSS_PERCENT   = 2.0
TAKE_PROFIT_PERCENT = 4.0
MAX_OPEN_TRADES     = 10
LOT_SIZE            = 0.01

ACCOUNT_BALANCE  = 10
RISK_PER_TRADE   = 0.01
STARTING_BALANCE = 10

# ---- DYNAMIC POSITION SIZING ----
PIP_VALUE = 0.0001
RISK_PER_TRADE_DYNAMIC = 1.5
TARGET_BALANCE = 20000

# ---- DYNAMIC RISK SCALING PARAMETERS ----
# Growth Scaler Parameters
BASE_RISK_PCT = 1.5              # Base risk percentage applied to account equity
STARTER_EQUITY = 10000.0         # Your starting account equity
BASELINE_VOLATILITY = 0.0005     # Baseline volatility for "normal" markets (price vol/√min)
MAX_GROWTH_MULTIPLIER = 1.4      # Max risk % = BASE_RISK_PCT * 1.4 (e.g., 1.5% -> 2.1% at high equity)
GROWTH_STEEPNESS = 3.0           # Controls steepness of growth curve (higher = faster ramp)
GROWTH_MIDPOINT = 0.693          # log(growth_ratio) where growth_mult = (1+MAX)/2)

# Drawdown Scaler Parameters
MIN_DD_THRESHOLD = 0.8           # Start reducing risk when equity < 80% of peak
MIN_DD_MULTIPLIER = 0.4          # At severe drawdown (e.g., 50% of peak), risk = 40% of base

# Volatility Adjustment Parameters
VOL_SENSITIVITY = 0.8            # How strongly volatility reduces risk (0.0=none, 1.0=aggressive)
MIN_VOL_MULTIPLIER = 0.6         # Never reduce risk below 60% of base
MAX_VOL_MULTIPLIER = 1.2         # Never increase risk above 120% of base

# Rate / risk limits shared across scalers
VOL_TARGET_DAILY = 0.012
TARGET_BUFFER = 0.25
TARGET_RISK_SCALE = 0.6
LATENCY_SL_MULTIPLIER = 0.5
MIN_RISK_PCT = 0.5
MAX_RISK_PCT = 2.5

# ---- DRAWDOWN LIMITS ----
MAX_DRAWDOWN_PERCENT   = 8.0
DRAWDOWN_HALT_PERCENT  = 8.0
DRAWDOWN_REDUCE_PERCENT = 4.0
CONSECUTIVE_LOSS_HALT  = 3

# ---- KELLY CRITERION POSITION SIZING ----
KELLY_MAX_FRACTION = 0.25
KELLY_USE_FRACTIONAL = True
KELLY_FRACTIONAL_FACTOR = 0.5

# ---- EXECUTION SETTINGS ----
LOT_STEP = 0.01
FILLING_MODE = "ORDER_FILLING_RETURN"  # Deriv only supports RETURN
SCALP_PROFIT_CLOSE_USD = 0.50
SCALP_MANAGEMENT_INTERVAL_SEC = 0.20
IDEMPOTENCY_TTL_HOURS = 24
BROKER_HEALTH_CHECK_INTERVAL = 30  # seconds
BROKER_MAX_DOWNTIME_SEC = 120  # 2 minutes

# ---- LOT SIZE QUANTIZER (Fable 5: Deriv only allows certain lot steps) ----
ALLOWED_LOT_STEPS = [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10,
                     0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.75, 1.00]

def quantize_lot_size(desired_lot):
    """Floor to nearest allowed Deriv lot step. Returns minimum 0.01 if desired < 0.01."""
    if desired_lot < 0.01:
        return 0.01
    for step in ALLOWED_LOT_STEPS:
        if desired_lot <= step:
            return step
    return ALLOWED_LOT_STEPS[-1]

# ---- CIRCUIT BREAKER ----
LLM_TIMEOUT_SEC = 10
LLM_MAX_RETRIES = 2
LLM_COOLDOWN_SEC = 30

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
# DATABASE PATHS (SPLIT ARCHITECTURE)
# ============================================
STATE_DB_PATH = "state.db"
TELEMETRY_DB_PATH = "telemetry.db"

# RAM disk for heartbeats (Linux: /dev/shm, Windows: %TEMP%)
HEARTBEAT_RAM_DIR = os.path.join(tempfile.gettempdir(), "trading_heartbeats")

# ============================================
# SELF-LEARNING CONFIGURATION
# ============================================

MIN_TRADES_BEFORE_ADAPTATION = 10  # Lower threshold — more trades = faster learning
WIN_RATE_ALERT_THRESHOLD = 40
WIN_RATE_PAUSE_THRESHOLD = 30
ADAPTATION_WINDOW = 20             # Tighter rolling window for faster strategy adaptation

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
