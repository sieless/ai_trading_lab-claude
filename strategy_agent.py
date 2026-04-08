# ============================================
# STRATEGY AGENT - PHASE 1
# Uses Session Manager as authority on hours
# Enforces Structured JSON output via Pydantic
# Implements FileLock for thread safety
# ============================================

from google import genai
from pydantic import BaseModel
import json
import time
from datetime import datetime
import MetaTrader5 as mt5
from filelock import FileLock
from config import GEMINI_API_KEY, PRIMARY_SYMBOL, CHAT_LOG, SYMBOLS
from market_utils import get_market_summary
from session_manager import get_timeframe_mt5
from state_manager import log_ai_analysis

# Initialize Gemini Client
client = genai.Client(api_key=GEMINI_API_KEY)
_symbol_index = 0

# --------------------------------------------
# PYDANTIC SCHEMA FOR STRUCTURED OUTPUT
# --------------------------------------------
class TradingSignal(BaseModel):
    signal: str
    reason: str
    confidence: int
    entry: float
    stop_loss: float
    take_profit: float
    burst_count: int

# --------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------
def read_chat():
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "r") as f:
                return json.load(f)
    except:
        return []

def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent": "StrategyAgent",
        "message": message,
        "time":   datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "w") as f:
                json.dump(chat, f, indent=2)
    except Exception as e:
        print(f"Chat log error: {e}")

def read_session():
    try:
        with FileLock("session_data.json.lock", timeout=5):
            with open("session_data.json", "r") as f:
                return json.load(f)
    except:
        return None

def read_news():
    try:
        with FileLock("news_data.json.lock", timeout=5):
            with open("news_data.json", "r") as f:
                return json.load(f)
    except:
        return None

def get_next_symbol():
    global _symbol_index
    session = read_session()
    if session:
        symbols = session.get("symbols", [PRIMARY_SYMBOL])
        if not symbols:
            return PRIMARY_SYMBOL
        symbol = symbols[_symbol_index % len(symbols)]
        _symbol_index += 1
        return symbol
    return PRIMARY_SYMBOL

def build_news_section():
    news_data = read_news()
    if not news_data:
        return "\nNEWS: No news data available - proceed with caution"

    news_impact    = news_data.get("impact", {})
    news_sentiment = news_data.get("sentiment", {})
    headlines      = news_data.get("headlines", [])

    section = (
        f"\nNEWS AND MARKET SENTIMENT:\n"
        f"News Impact Level: {news_impact.get('overall_impact', 'UNKNOWN')}\n"
        f"Safe To Trade:     {news_impact.get('safe_to_trade', True)}\n"
        f"News Reason:       {news_impact.get('reason', 'No data')}\n"
        f"News Sentiment:    {news_sentiment.get('sentiment', 'NEUTRAL')} "
        f"(score: {news_sentiment.get('score', 50)}/100)\n"
        f"Latest Headlines:"
    )
    for article in headlines[:3]:
        title = article.get("title", "")
        if len(title) > 80: title = title[:77] + "..."
        section += f"\n  - {title}"
    return section

def build_fear_greed_section():
    """Build Fear and Greed context for Gemini prompt"""
    try:
        with open("fear_greed_data.json", "r") as f:
            fg = json.load(f)
        fg_data = fg.get("fear_greed", {})
        interp  = fg.get("interpretation", {})
        return (
            f"\nFEAR AND GREED INDEX:\n"
            f"Value:       {fg_data.get('value', 50)}/100\n"
            f"Label:       {fg_data.get('label', 'Neutral')}\n"
            f"Sentiment:   {interp.get('sentiment', 'NEUTRAL')}\n"
            f"Crypto Bias: {interp.get('crypto_bias', 'NEUTRAL')}\n"
            f"Guidance:    {interp.get('guidance', 'Normal conditions')}"
        )
    except:
        return "\nFEAR AND GREED: No data available"

def build_session_section():
    session = read_session()
    if not session:
        return "\nSESSION: Unknown session"
    return (
        f"\nTRADING SESSION CONTEXT:\n"
        f"Session:     {session.get('session', 'UNKNOWN')}\n"
        f"Mode:        {session.get('mode', 'SWING')}\n"
        f"Timeframe:   {session.get('timeframe', 'M15')}\n"
        f"TP Target:   {session.get('tp_pips', 30)} pips\n"
        f"SL Target:   {session.get('sl_pips', 20)} pips\n"
        f"Min Conf:    {session.get('min_confidence', 60)}%\n"
        f"Description: {session.get('description', 'Standard trading')}"
    )

def log_api_saved():
    try:
        with FileLock("api_tracker.json.lock", timeout=5):
            try:
                with open("api_tracker.json", "r") as f:
                    data = json.load(f)
            except:
                data = {"tokens_saved": 0, "date": datetime.now().strftime("%Y-%m-%d")}
            
            # Reset daily
            if data["date"] != datetime.now().strftime("%Y-%m-%d"):
                data = {"tokens_saved": 0, "date": datetime.now().strftime("%Y-%m-%d")}
                
            data["tokens_saved"] += 1
            
            with open("api_tracker.json", "w") as f:
                json.dump(data, f, indent=2)
    except Exception as e:
        pass

def ask_gemini(summary, session_data):
    session_section = build_session_section()
    
    # Dual-Engine Branching Logic
    mode = session_data.get("mode", "SWING") if session_data else "SWING"
    timeframe = session_data.get("timeframe", "M15") if session_data else "M15"
    
    is_synthetic = "Index" in summary['symbol'] or "Boom" in summary['symbol'] or "Crash" in summary['symbol']
    
    if mode in ["SCALP", "AGGRESSIVE_SCALP"] or is_synthetic:
        news_section = f"\nNEWS: [Synthetic Asset or SCALP MODE - Ignoring Macro News to focus on Tick Volatility]"
        engine_context = f"You are the MICRO-SCALPING engine running on {timeframe} charts. Focus completely on momentum and mathematical volatility. Ignore macro-economic news."
    else:
        news_section = build_news_section()
        engine_context = f"You are the MACRO-SWING engine running on {timeframe} charts. Focus on structural trends and fundamental news sentiment."

    prompt = f"""You are a professional forex and crypto trading analyst.
This is a demo research account. No real money is involved.
{engine_context}

Complete market analysis for {summary['symbol']}
Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

PRICE DATA:
Current Price: {summary['current_price']}
Open:          {summary['open']}
High:          {summary['high']}
Low:           {summary['low']}
Recent Change: {summary['change_pips']} pips

TREND ANALYSIS:
Overall Trend: {summary['trend']}
MA20:          {summary['ma20']}
MA50:          {summary['ma50']}
MA200:         {summary['ma200']}

MOMENTUM INDICATORS:
RSI(14):  {summary['rsi']} - {summary['rsi_condition']}
MACD:     {summary['macd']} | Signal: {summary['macd_signal']} | {summary['macd_cross']}
Candle Closes (5): {" -> ".join(map(str, summary.get('close_history', [])))}

VOLATILITY:
Bollinger Upper: {summary['bb_upper']}
Bollinger Lower: {summary['bb_lower']}
Price Position:  {summary['bb_position']}
{news_section}
{session_section}

IMPORTANT RULES:
- If news impact is HIGH or EXTREME and you are the MACRO-SWING engine, signal must be HOLD.
- If you are the MICRO-SCALPING engine, ignore news completely and trade pure momentum.
- If news sentiment is BEARISH and trend is DOWN, lean towards SELL
- If news sentiment is BULLISH and trend is UP, lean towards BUY
- Confidence must reflect how many indicators agree with each other
- Stop loss must be at least 0.2% away from entry price
- burst_count rule: Default is 1. If executing a high-confidence scalp on Synthetic Indices, you may output up to 100 to blast concurrently and capture a micro-surge.

Analyze the data and provide a trading signal strictly conforming to the requested JSON schema."""

    # Using Structured Outputs (JSON Schema)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": TradingSignal,
        },
    )
    
    # The response is now guaranteed to be parseable JSON matching the Pydantic schema
    return response.text

def save_signal(signal_dict):
    try:
        with FileLock("latest_signal.json.lock", timeout=5):
            with open("latest_signal.json", "w") as f:
                json.dump(signal_dict, f, indent=2)
    except Exception as e:
        print(f"Error saving signal: {e}")

# --------------------------------------------
# MAIN LOOP
# --------------------------------------------
def run():
    print("=" * 55)
    print("STRATEGY AGENT - PHASE 1")
    print("LLM Structured JSON Outputs: Active")
    print("FileLock Protection: Active")
    print("=" * 55)
    print("Press CTRL+C to stop\n")

    if not mt5.initialize():
        print("ERROR: Could not connect to MetaTrader 5")
        return

    while True:
        try:
            session_data = read_session()

            if session_data:
                session   = session_data.get("session", "UNKNOWN")
                mode      = session_data.get("mode", "SWING")
                timeframe_str = session_data.get("timeframe", "M15")
                good_time = session_data.get("good_to_trade", True)
                symbols   = session_data.get("symbols", [PRIMARY_SYMBOL])
            else:
                session   = "UNKNOWN"
                mode      = "SWING"
                timeframe_str = "M15"
                good_time = True
                symbols   = [PRIMARY_SYMBOL]

            print(f"[{datetime.now().strftime('%H:%M:%S')}] Session: {session} | Mode: {mode} | TF: {timeframe_str} | Symbols: {len(symbols)} available")

            if not good_time:
                print(f"  Session Manager says closed - skipping\n")
                time.sleep(60)
                continue

            symbol = get_next_symbol()
            print(f"  Analyzing: {symbol} ({symbols.index(symbol) + 1 if symbol in symbols else '?'}/{len(symbols)} in rotation)")

            mt5_tf = get_timeframe_mt5(timeframe_str)
            summary = get_market_summary(symbol, timeframe=mt5_tf)

            if not summary:
                print(f"  No data for {symbol} - skipping\n")
                time.sleep(30)
                continue

            print(f"  Price: {summary['current_price']} | Trend: {summary['trend']}")
            print(f"  RSI:   {summary['rsi']} ({summary['rsi_condition']}) | MACD: {summary['macd_cross']}\n")

            # Phase 2: API Token Bucket (Math-only filter)
            rsi = summary.get("rsi", 50)
            trend = summary.get("trend", "NEUTRAL")
            
            is_synthetic = "Index" in symbol or "Boom" in symbol or "Crash" in symbol
            
            if 40 < rsi < 60 and trend == "NEUTRAL" and not is_synthetic:
                print("  [API TOKEN BUCKET] Dead zone detected (RSI: 40-60 & Neutral Trend).")
                print("  Skipping expensive LLM inference to save tokens and prevent 429 timeouts.\n")
                log_api_saved()
                time.sleep(30)
                continue

            print(f"  Sending to Gemini AI (JSON Mode)...")
            response_json = ask_gemini(summary, session_data)
            
            # Safely parse the guaranteed JSON response
            signal = json.loads(response_json)
            signal["symbol"] = symbol # Inject symbol back into the output
            
            save_signal(signal)
            
            # Phase 3: Log Omniscient Telemetry (Black Box)
            log_ai_analysis(summary, signal)

            print(f"  Signal:      {signal['signal']}")
            print(f"  Reason:      {signal['reason']}")
            print(f"  Confidence:  {signal['confidence']}%")
            print(f"  Entry:       {signal['entry']}")
            print(f"  Stop Loss:   {signal['stop_loss']}")
            print(f"  Take Profit: {signal['take_profit']}\n")

            post_to_chat(
                f"Gemini: {signal['signal']} {symbol} | "
                f"Session: {session} | "
                f"Conf:{signal['confidence']}% | "
                f"{signal['reason']}"
            )

            time.sleep(60)

        except KeyboardInterrupt:
            print("\nStrategy Agent stopped")
            break
        except Exception as e:
            print(f"Error in Strategy Agent: {e}")
            time.sleep(15)

    mt5.shutdown()

if __name__ == "__main__":
    run()