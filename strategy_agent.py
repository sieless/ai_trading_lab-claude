# ============================================
# STRATEGY AGENT - V4 (INDEPENDENT LOOPS)
# Each strategy runs in its own thread
# ORB: XAUUSD only, 5min check
# PCB: all symbols, 1min check
# Mean Reversion: all symbols, 1min check
# Momentum Breakout: all symbols, 1min check
# ============================================

from pydantic import BaseModel
import json
import time
import os
import threading
from datetime import datetime
import MetaTrader5 as mt5
from filelock import FileLock
from config import PRIMARY_SYMBOL, CHAT_LOG, MAX_OPEN_TRADES
from market_utils import get_market_summary
from session_manager import get_timeframe_mt5
from state_manager import log_ai_analysis, heartbeat
from strategies.strategy_router import StrategyRouter
from strategies.orb_strategy import ORBStrategy
from strategies.pcb_strategy import PCBStrategy
from strategies.mean_reversion import MeanReversionStrategy
from strategies.momentum_breakout import MomentumBreakoutStrategy
from logging_setup import setup_logger, start_health_server
from knowledge_base import find_similar_trades as kb_find_similar, is_available as kb_available

PAUSED_FILE = "paused.flag"

logger = setup_logger("StrategyAgent")

_symbol_index = 0
_lock = threading.Lock()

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
        logger.error(f"Chat log error: {e}")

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

def read_fear_greed():
    try:
        with FileLock("fear_greed_data.json.lock", timeout=3):
            with open("fear_greed_data.json", "r") as f:
                return json.load(f)
    except:
        return None

def read_open_trades_count():
    try:
        with FileLock("open_trades.json.lock", timeout=3):
            with open("open_trades.json", "r") as f:
                return len(json.load(f))
    except:
        return 0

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

# --------------------------------------------
# PROMPT BUILDING (Ponytail v2 - compressed)
# --------------------------------------------
def build_trading_prompt(summary, session_data):
    mode = (session_data or {}).get("mode", "SWING")
    is_synthetic = "Index" in summary['symbol'] or "Boom" in summary['symbol'] or "Crash" in summary['symbol']
    engine = "SCALP: ignore news, trade momentum" if (mode in ["SCALP", "AGGRESSIVE_SCALP"] or is_synthetic) else "SWING: structural trends + news"

    return (
        f"Symbol: {summary['symbol']} | Engine: {engine}\n"
        f"Price: {summary['current_price']} | Trend: {summary['trend']} | Session: {(session_data or {}).get('session', 'UNKNOWN')}\n"
        f"RSI: {summary['rsi']} ({summary['rsi_condition']}) | MACD: {summary['macd_cross']}\n"
        f"BB: {summary['bb_position']} | ATR: {summary.get('atr', 0):.5f}\n"
        f"MA20: {summary['ma20']} MA50: {summary['ma50']} MA200: {summary['ma200']}\n"
        f"Change: {summary['change_pips']} pips\n"
        f"Signal (BUY|SELL|HOLD) with entry, SL, TP, confidence>75, 1-sentence reason"
    )

def save_signal(signal_dict, source="unknown"):
    try:
        signal_dict["time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        signal_dict["source"] = source
        with FileLock("latest_signal.json.lock", timeout=5):
            with open("latest_signal.json", "w") as f:
                json.dump(signal_dict, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving signal: {e}")


def get_session_symbols():
    """Get current session symbols from session_data.json."""
    session = read_session()
    if session:
        return session.get("symbols", [PRIMARY_SYMBOL])
    return [PRIMARY_SYMBOL]


def is_paused():
    """Check if system is paused."""
    return os.path.exists(PAUSED_FILE)

# --------------------------------------------
# INDEPENDENT STRATEGY LOOPS
# --------------------------------------------
def run_orb_loop():
    """Dedicated ORB loop for XAUUSD only. Runs every 5 minutes."""
    logger.info("ORB Loop started - monitoring XAUUSD")
    orb = ORBStrategy()

    while True:
        try:
            if is_paused():
                time.sleep(10)
                continue

            if not mt5.initialize():
                logger.error("ORB Loop: MT5 connection lost, retrying...")
                time.sleep(30)
                continue

            session_data = read_session()
            good_time = session_data.get("good_to_trade", True) if session_data else True

            if not good_time:
                time.sleep(60)
                continue

            summary = get_market_summary("XAUUSD")
            if not summary:
                logger.info("ORB Loop: No data for XAUUSD")
                time.sleep(300)
                continue

            signal = orb.generate(summary)

            if signal and signal.get("confidence", 0) >= 65:
                signal["symbol"] = "XAUUSD"
                with _lock:
                    save_signal(signal, source="orb_breakout")
                logger.info(f"ORB Signal: {signal['signal']} XAUUSD @ {signal['entry']}")
                logger.info(f"  Confidence: {signal['confidence']}% | SL: {signal['stop_loss']} | TP: {signal['take_profit']}")

                post_to_chat(
                    f"ORB: {signal['signal']} XAUUSD | "
                    f"Conf:{signal['confidence']}% | "
                    f"{signal.get('reason', '')[:80]}"
                )
            else:
                logger.debug("ORB Loop: No signal for XAUUSD")

        except Exception as e:
            logger.error(f"ORB Loop error: {e}")

        time.sleep(300)  # 5 minutes


def run_pcb_loop():
    """PCB loop for all session symbols. Runs every 60 seconds."""
    logger.info("PCB Loop started - monitoring Precious Candle Breakthrough")
    pcb = PCBStrategy()

    while True:
        try:
            if is_paused():
                time.sleep(10)
                continue

            if not mt5.initialize():
                logger.error("PCB Loop: MT5 connection lost, retrying...")
                time.sleep(30)
                continue

            session_data = read_session()
            good_time = session_data.get("good_to_trade", True) if session_data else True

            if not good_time:
                time.sleep(60)
                continue

            symbols = get_session_symbols()

            for symbol in symbols:
                try:
                    summary = get_market_summary(symbol)
                    if not summary:
                        continue

                    signal = pcb.generate(summary)

                    if signal and signal.get("confidence", 0) >= 65:
                        signal["symbol"] = symbol
                        with _lock:
                            save_signal(signal, source="pcb_breakout")
                        logger.info(f"PCB Signal: {signal['signal']} {symbol} @ {signal['entry']}")
                        logger.info(f"  Confidence: {signal['confidence']}% | SL: {signal['stop_loss']} | TP: {signal['take_profit']}")

                        post_to_chat(
                            f"PCB: {signal['signal']} {symbol} | "
                            f"Conf:{signal['confidence']}% | "
                            f"{signal.get('reason', '')[:80]}"
                        )
                        time.sleep(5)

                except Exception as e:
                    logger.error(f"PCB Loop error for {symbol}: {e}")

        except Exception as e:
            logger.error(f"PCB Loop error: {e}")

        time.sleep(60)  # 1 minute


def run_mean_reversion_loop():
    """Mean Reversion loop for all session symbols. Runs every 60 seconds."""
    logger.info("Mean Reversion Loop started")
    mr = MeanReversionStrategy()

    while True:
        try:
            if is_paused():
                time.sleep(10)
                continue

            if not mt5.initialize():
                logger.error("MR Loop: MT5 connection lost, retrying...")
                time.sleep(30)
                continue

            session_data = read_session()
            good_time = session_data.get("good_to_trade", True) if session_data else True

            if not good_time:
                time.sleep(60)
                continue

            symbols = get_session_symbols()

            for symbol in symbols:
                try:
                    summary = get_market_summary(symbol)
                    if not summary:
                        continue

                    signal = mr.generate(summary)

                    if signal and signal.get("confidence", 0) >= 65:
                        signal["symbol"] = symbol
                        with _lock:
                            save_signal(signal, source="mean_reversion")
                        logger.info(f"MR Signal: {signal['signal']} {symbol} @ {signal['entry']}")
                        logger.info(f"  Confidence: {signal['confidence']}% | SL: {signal['stop_loss']} | TP: {signal['take_profit']}")

                        post_to_chat(
                            f"MEAN_REVERSION: {signal['signal']} {symbol} | "
                            f"Conf:{signal['confidence']}% | "
                            f"{signal.get('reason', '')[:80]}"
                        )
                        time.sleep(5)  # Small delay between symbols

                except Exception as e:
                    logger.error(f"MR Loop error for {symbol}: {e}")

        except Exception as e:
            logger.error(f"Mean Reversion Loop error: {e}")

        time.sleep(60)  # 1 minute


def run_momentum_loop():
    """Momentum Breakout loop for all session symbols. Runs every 60 seconds."""
    logger.info("Momentum Breakout Loop started")
    mb = MomentumBreakoutStrategy()

    while True:
        try:
            if is_paused():
                time.sleep(10)
                continue

            if not mt5.initialize():
                logger.error("Momentum Loop: MT5 connection lost, retrying...")
                time.sleep(30)
                continue

            session_data = read_session()
            good_time = session_data.get("good_to_trade", True) if session_data else True

            if not good_time:
                time.sleep(60)
                continue

            symbols = get_session_symbols()

            for symbol in symbols:
                try:
                    summary = get_market_summary(symbol)
                    if not summary:
                        continue

                    signal = mb.generate(summary)

                    if signal and signal.get("confidence", 0) >= 65:
                        signal["symbol"] = symbol
                        with _lock:
                            save_signal(signal, source="momentum_breakout")
                        logger.info(f"MB Signal: {signal['signal']} {symbol} @ {signal['entry']}")
                        logger.info(f"  Confidence: {signal['confidence']}% | SL: {signal['stop_loss']} | TP: {signal['take_profit']}")

                        post_to_chat(
                            f"MOMENTUM: {signal['signal']} {symbol} | "
                            f"Conf:{signal['confidence']}% | "
                            f"{signal.get('reason', '')[:80]}"
                        )
                        time.sleep(5)  # Small delay between symbols

                except Exception as e:
                    logger.error(f"Momentum Loop error for {symbol}: {e}")

        except Exception as e:
            logger.error(f"Momentum Loop error: {e}")

        time.sleep(60)  # 1 minute


# --------------------------------------------
# MAIN FUNCTION (spawns independent loops)
# --------------------------------------------
def run():
    logger.info("StrategyAgent V4 started - Independent Loops")
    start_health_server("StrategyAgent", 8083)

    if not mt5.initialize():
        logger.error("Could not connect to MetaTrader 5")
        return

    logger.info("MT5 connected. Starting independent strategy loops...")

    # Spawn 4 independent strategy loops as daemon threads
    threads = []

    orb_thread = threading.Thread(target=run_orb_loop, name="ORB-Loop", daemon=True)
    orb_thread.start()
    threads.append(orb_thread)
    logger.info("ORB Loop thread started")

    pcb_thread = threading.Thread(target=run_pcb_loop, name="PCB-Loop", daemon=True)
    pcb_thread.start()
    threads.append(pcb_thread)
    logger.info("PCB Loop thread started")

    mr_thread = threading.Thread(target=run_mean_reversion_loop, name="MR-Loop", daemon=True)
    mr_thread.start()
    threads.append(mr_thread)
    logger.info("Mean Reversion Loop thread started")

    mb_thread = threading.Thread(target=run_momentum_loop, name="MB-Loop", daemon=True)
    mb_thread.start()
    threads.append(mb_thread)
    logger.info("Momentum Breakout Loop thread started")

    logger.info(f"All {len(threads)} strategy loops running")

    # Keep main thread alive for heartbeat
    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("StrategyAgent", pid=os.getpid())
                _last_hb = now

            # Check if any thread died and restart
            for i, thread in enumerate(threads):
                if not thread.is_alive():
                    logger.warning(f"Thread {thread.name} died. Restarting...")
                    if thread.name == "ORB-Loop":
                        new_thread = threading.Thread(target=run_orb_loop, name="ORB-Loop", daemon=True)
                    elif thread.name == "MR-Loop":
                        new_thread = threading.Thread(target=run_mean_reversion_loop, name="MR-Loop", daemon=True)
                    else:
                        new_thread = threading.Thread(target=run_momentum_loop, name="MB-Loop", daemon=True)
                    new_thread.start()
                    threads[i] = new_thread

            time.sleep(15)

        except KeyboardInterrupt:
            logger.info("StrategyAgent stopped")
            break
        except Exception as e:
            logger.error(f"Error in Strategy Agent main: {e}")
            time.sleep(15)

if __name__ == "__main__":
    run()
