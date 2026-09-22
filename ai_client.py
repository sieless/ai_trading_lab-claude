# ============================================
# AI CLIENT - Unified LLM Interface v3
# Primary: Ollama (local)
# Fallback: NVIDIA NIM
# Last Resort: Google Gemini -> Rule-based
# Features: Smart routing, circuit breaker,
#           token bucket rate limiting,
#           Pydantic structured JSON output
# ============================================

import json
import logging
from typing import Any, Optional, Type

from ai_router import get_router, RouteManager

logger = logging.getLogger(__name__)

# ---- Rule-Based Fallback (no API needed) ----
def rule_based_signal(summary: dict) -> dict:
    symbol = summary.get("symbol", "UNKNOWN")
    rsi = summary.get("rsi", 50)
    trend = summary.get("trend", "NEUTRAL")
    macd_cross = summary.get("macd_cross", "NEUTRAL")
    current_price = summary.get("current_price", 0)
    bb_upper = summary.get("bb_upper", 0)
    bb_lower = summary.get("bb_lower", 0)
    atr = summary.get("atr", 0.001)

    signal = "HOLD"
    confidence = 50
    reason = "Rule-based fallback: "
    burst = 1

    if rsi < 30 and trend == "UP":
        signal = "BUY"
        confidence = 65
        reason += "Oversold + UP trend"
    elif rsi > 70 and trend == "DOWN":
        signal = "SELL"
        confidence = 65
        reason += "Overbought + DOWN trend"
    elif rsi < 30:
        signal = "BUY"
        confidence = 60
        reason += "Oversold bounce play"
    elif rsi > 70:
        signal = "SELL"
        confidence = 60
        reason += "Overbought reversal play"
    elif macd_cross == "BULLISH" and trend != "DOWN":
        signal = "BUY"
        confidence = 60
        reason += "MACD bullish cross"
    elif macd_cross == "BEARISH" and trend != "UP":
        signal = "SELL"
        confidence = 60
        reason += "MACD bearish cross"
    else:
        reason += "No clear signal, holding"

    sl_distance = atr * 4.0
    tp_distance = atr * 6.0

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

    # Deriv-correct position sizing: calculate SL steps for RiskAgent
    tick_size = summary.get("tick_size", 0.01)
    sl_steps = max(1, int(sl_distance / tick_size)) if tick_size else 1

    return {
        "signal": signal,
        "reason": reason,
        "confidence": confidence,
        "entry": entry,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "burst_count": burst,
        "signal_strength": 0.8 if signal in ("BUY", "SELL") else 0.0,
        "sl_steps": sl_steps
    }

# ---- Main AIClient (delegates to RouteManager) ----
class AIClient:
    def __init__(self):
        self._router = get_router()

    def test(self) -> str:
        return self._router.get_route_status()

    def generate_structured(self, prompt: str, schema: Type, **kwargs) -> Optional[Any]:
        return self._router.generate(
            prompt=prompt,
            schema=schema,
            temperature=kwargs.get("temperature", 0.2),
            max_tokens=kwargs.get("max_tokens", 1024),
        )

    def generate_text(self, prompt: str, **kwargs) -> Optional[str]:
        return self._router.generate_text(
            prompt=prompt,
            temperature=kwargs.get("temperature", 0.2),
            max_tokens=kwargs.get("max_tokens", 1024),
        )

    def generate_trading_signal(self, summary: dict, session_data: dict,
                                 schema: Type) -> dict:
        from strategy_agent import build_trading_prompt
        prompt = build_trading_prompt(summary, session_data)

        result = self.generate_structured(
            prompt=prompt,
            schema=schema,
            temperature=0.2,
            max_tokens=512
        )

        if result is None:
            logger.warning("AI unavailable - using rule-based fallback")
            result_dict = rule_based_signal(summary)
            if schema:
                result = schema(**result_dict)
            else:
                result = result_dict

        return result

# ---- Singleton ----
_client_instance: Optional[AIClient] = None

def get_ai_client() -> AIClient:
    global _client_instance
    if _client_instance is None:
        _client_instance = AIClient()
    return _client_instance
