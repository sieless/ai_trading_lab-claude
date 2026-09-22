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

class MeanReversionStrategy:
    def __init__(self):
        self.name = "mean_reversion"
        self.structure_detector = StructureDetector()

    def generate(self, summary: dict) -> Optional[dict]:
        symbol = summary.get("symbol", "UNKNOWN")
        rsi = summary.get("rsi", 50)
        current_price = summary.get("current_price", 0)
        bb_upper = summary.get("bb_upper", 0)
        bb_lower = summary.get("bb_lower", 0)
        bb_middle = summary.get("bb_middle", 0)
        atr = summary.get("atr", 0.001)
        trend = summary.get("trend", "NEUTRAL")

        signal = "HOLD"
        confidence = 0
        reason = ""
        burst = 1

        # Get BOS confirmation
        bos = self.structure_detector.detect_bos(symbol, current_price)
        bos_confirms_buy = bos and bos.direction == "BULLISH"
        bos_confirms_sell = bos and bos.direction == "BEARISH"

        # Oversold bounce: RSI < 30, price near lower BB, trend UP or NEUTRAL
        if rsi < 30 and current_price <= bb_lower * 1.01 and trend != "DOWN":
            signal = "BUY"
            confidence = 75 if bos_confirms_buy else 60
            reason = f"Oversold bounce (RSI={rsi:.1f}, price at lower BB)"
            if bos_confirms_buy:
                reason += f" + BOS bullish confirmation"
        # Overbought rejection: RSI > 70, price near upper BB, trend DOWN or NEUTRAL
        elif rsi > 70 and current_price >= bb_upper * 0.99 and trend != "UP":
            signal = "SELL"
            confidence = 75 if bos_confirms_sell else 60
            reason = f"Overbought rejection (RSI={rsi:.1f}, price at upper BB)"
            if bos_confirms_sell:
                reason += f" + BOS bearish confirmation"
        # Moderate RSI with BB touch (lower confidence)
        elif rsi < 35 and current_price <= bb_lower * 1.005:
            signal = "BUY"
            confidence = 65 if bos_confirms_buy else 55
            reason = f"Near oversold + lower BB touch (RSI={rsi:.1f})"
        elif rsi > 65 and current_price >= bb_upper * 0.995:
            signal = "SELL"
            confidence = 65 if bos_confirms_sell else 55
            reason = f"Near overbought + upper BB touch (RSI={rsi:.1f})"
        else:
            return None

        sl_distance = atr * 3.0
        base_tp_distance = atr * 5.0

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
