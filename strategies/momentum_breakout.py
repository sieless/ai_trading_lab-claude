import logging
from typing import Optional
from strategies.lot_sizing import calculate_lot_size
from structures import StructureDetector

logger = logging.getLogger(__name__)

# Session-based TP multipliers
SESSION_TP_MULTIPLIER = {
    "LONDON": 1.2,
    "NEW_YORK": 1.1,
    "NEWYORK": 1.1,
    "TOKYO": 0.8,
    "LONDON_NEWYORK": 1.3,
    "LONDON_NY": 1.3,
    "ASIAN": 0.8,
}


def get_session_tp_multiplier(session):
    """Get TP multiplier based on current trading session."""
    return SESSION_TP_MULTIPLIER.get(session, 1.0)

class MomentumBreakoutStrategy:
    def __init__(self):
        self.name = "momentum_breakout"
        self.structure_detector = StructureDetector()

    def generate(self, summary: dict) -> Optional[dict]:
        symbol = summary.get("symbol", "UNKNOWN")
        current_price = summary.get("current_price", 0)
        rsi = summary.get("rsi", 50)
        trend = summary.get("trend", "NEUTRAL")
        macd_cross = summary.get("macd_cross", "NEUTRAL")
        bb_upper = summary.get("bb_upper", 0)
        bb_lower = summary.get("bb_lower", 0)
        atr = summary.get("atr", 0.001)

        signal = "HOLD"
        confidence = 0
        reason = ""
        burst = 1

        # Get BOS confirmation
        bos = self.structure_detector.detect_bos(symbol, current_price)
        bos_confirms_buy = bos and bos.direction == "BULLISH"
        bos_confirms_sell = bos and bos.direction == "BEARISH"
        bos_conflicts_buy = bos and bos.direction == "BEARISH"
        bos_conflicts_sell = bos and bos.direction == "BULLISH"

        # Bullish momentum: MACD bullish cross + RSI 50-70 + uptrend
        if macd_cross == "BULLISH" and 50 <= rsi <= 70 and trend == "UP":
            if bos_conflicts_buy:
                return None  # Skip if BOS conflicts
            signal = "BUY"
            confidence = 80 if bos_confirms_buy else 70
            reason = f"Bullish momentum (MACD cross + RSI={rsi:.1f} + UP trend)"
            if bos_confirms_buy:
                reason += f" + BOS confirmation"
        # Bearish momentum: MACD bearish cross + RSI 30-50 + downtrend
        elif macd_cross == "BEARISH" and 30 <= rsi <= 50 and trend == "DOWN":
            if bos_conflicts_sell:
                return None  # Skip if BOS conflicts
            signal = "SELL"
            confidence = 80 if bos_confirms_sell else 70
            reason = f"Bearish momentum (MACD cross + RSI={rsi:.1f} + DOWN trend)"
            if bos_confirms_sell:
                reason += f" + BOS confirmation"
        # Price breakout above upper BB with strong RSI
        elif current_price > bb_upper and rsi > 60 and trend != "DOWN":
            if bos_conflicts_buy:
                return None  # Skip if BOS conflicts
            signal = "BUY"
            confidence = 70 if bos_confirms_buy else 60
            reason = f"Breakout above upper BB (RSI={rsi:.1f})"
            if bos_confirms_buy:
                reason += f" + BOS confirmation"
        # Price breakdown below lower BB with weak RSI
        elif current_price < bb_lower and rsi < 40 and trend != "UP":
            if bos_conflicts_sell:
                return None  # Skip if BOS conflicts
            signal = "SELL"
            confidence = 70 if bos_confirms_sell else 60
            reason = f"Breakdown below lower BB (RSI={rsi:.1f})"
            if bos_confirms_sell:
                reason += f" + BOS confirmation"
        else:
            return None

        sl_distance = atr * 3.5
        base_tp_distance = atr * 6.0

        # Apply session TP multiplier
        session = summary.get("session", "UNKNOWN")
        tp_mult = get_session_tp_multiplier(session)
        tp_distance = base_tp_distance * tp_mult

        if signal == "BUY":
            entry = current_price
            stop_loss = round(current_price - sl_distance, 5)
            take_profit = round(current_price + tp_distance, 5)
        elif signal == "SELL":
            entry = current_price
            stop_loss = round(current_price + sl_distance, 5)
            take_profit = round(current_price - tp_distance, 5)
        else:
            entry = current_price
            stop_loss = 0
            take_profit = 0

        logger.info(f"[{self.name}] {signal} {symbol} (conf={confidence}, reason={reason})")
        signal_dict = {
            "symbol": symbol,
            "signal": signal,
            "confidence": confidence,
            "reason": reason,
            "entry": entry,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "burst_count": burst,
            "strategy": self.name,
            "session": summary.get("session", "UNKNOWN"),
        }
        lot_info = calculate_lot_size(signal_dict)
        signal_dict["lot_size"] = lot_info["lot_size"]
        signal_dict["lot_info"] = lot_info
        return signal_dict
