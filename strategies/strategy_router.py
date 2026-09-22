from typing import Optional, Type
from dataclasses import dataclass

from .mean_reversion import MeanReversionStrategy
from .momentum_breakout import MomentumBreakoutStrategy
from .orb_strategy import ORBStrategy
from .pcb_strategy import PCBStrategy
from ai_router import get_router
from logging_setup import setup_logger
from debate_graph import run_debate

logger = setup_logger("StrategyRouter")

BORDERLINE_MIN = 65
BORDERLINE_MAX = 85
HIGH_CONFIDENCE = 85

@dataclass
class RouteResult:
    signal: dict
    source: str
    llm_debated: bool = False

class StrategyRouter:
    def __init__(self):
        self.strategies = [
            ORBStrategy(),      # ORB strategy (XAUUSD 5min)
            PCBStrategy(),      # PCB strategy (Precious Candle Breakthrough)
            MeanReversionStrategy(),
            MomentumBreakoutStrategy(),
        ]
        self.router = get_router()

    def route(self, summary: dict, session_data: dict = None,
              llm_schema: Type = None,
              fear_greed: dict = None, news: dict = None,
              open_trades: int = 0, max_trades: int = 3) -> Optional[RouteResult]:
        best_signal = None
        best_conf = 0

        for strategy in self.strategies:
            try:
                sig = strategy.generate(summary)
                if sig and sig["confidence"] > best_conf:
                    best_signal = sig
                    best_conf = sig["confidence"]
            except Exception as e:
                logger.warning(f"Strategy {strategy.name} failed: {e}")

        if best_signal is None:
            logger.info("No rule-based signal — delegating to LLM")
            return self._call_llm(summary, session_data, llm_schema)

        conf = best_signal["confidence"]

        if conf >= HIGH_CONFIDENCE:
            logger.info(f"High-confidence rule signal ({conf}) — accepting directly")
            return RouteResult(signal=best_signal, source=best_signal["strategy"], llm_debated=False)

        if BORDERLINE_MIN <= conf <= BORDERLINE_MAX:
            logger.info(f"Borderline signal ({conf}) — triggering multi-agent debate")
            if fear_greed is not None and news is not None:
                debate_result = run_debate(summary, session_data or {}, fear_greed, news, open_trades, max_trades)
                if debate_result is not None:
                    signal_dict = {
                        "signal": debate_result.signal,
                        "entry": debate_result.entry,
                        "stop_loss": debate_result.stop_loss,
                        "take_profit": debate_result.take_profit,
                        "confidence": debate_result.confidence,
                        "reason": debate_result.reason,
                        "strategy": "debate_graph",
                        "burst_count": 1
                    }
                    if signal_dict["signal"] != "HOLD":
                        return RouteResult(
                            signal=signal_dict,
                            source="debate_graph",
                            llm_debated=True
                        )
            logger.info("Debate declined or context missing — falling back to LLM")
            llm_result = self._call_llm(summary, session_data, llm_schema)
            if llm_result:
                llm_sig = llm_result.signal
                # Normalise to dict in case LLM returned a Pydantic model
                if hasattr(llm_sig, 'model_dump'):
                    llm_sig = llm_sig.model_dump()
                elif hasattr(llm_sig, '__dict__'):
                    llm_sig = {k: v for k, v in llm_sig.__dict__.items() if not k.startswith('_')}
                if isinstance(llm_sig, dict) and llm_sig.get("signal") != "HOLD":
                    return RouteResult(
                        signal=llm_sig,
                        source="llm_debate",
                        llm_debated=True
                    )
            logger.info("LLM declined borderline — using rule signal as default")
            return RouteResult(signal=best_signal, source=best_signal["strategy"], llm_debated=False)

        logger.info(f"Low-confidence rule signal ({conf}) — delegating to LLM")
        return self._call_llm(summary, session_data, llm_schema)

    def _call_llm(self, summary: dict, session_data: dict,
                  schema: Type) -> Optional[RouteResult]:
        if schema is None:
            return None

        from strategy_agent import build_trading_prompt
        prompt = build_trading_prompt(summary, session_data or {})

        result = self.router.generate(
            prompt=prompt,
            schema=schema,
            temperature=0.2,
            max_tokens=512,
        )

        if result is None:
            from ai_client import rule_based_signal
            logger.warning("All LLM providers failed — using rule-based fallback")
            fallback = rule_based_signal(summary)
            # fallback is already a dict — use directly
            return RouteResult(
                signal=fallback,
                source="rule_fallback",
                llm_debated=False,
            )

        # Normalise LLM result to dict (may be a Pydantic model)
        if hasattr(result, 'model_dump'):
            result = result.model_dump()
        elif hasattr(result, '__dict__'):
            result = {k: v for k, v in result.__dict__.items() if not k.startswith('_')}

        return RouteResult(signal=result, source="llm", llm_debated=True)
