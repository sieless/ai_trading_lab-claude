from typing import Optional, Type
from datetime import datetime
from logging_setup import setup_logger
from ai_router import get_router
from state_manager import make_cache_key, get_cached_response, set_cached_response
import json

logger = setup_logger("DebateGraph")


class AnalystReport:
    def __init__(self, role: str, bias: str, confidence: float, reasoning: str):
        self.role = role
        self.bias = bias
        self.confidence = confidence
        self.reasoning = reasoning

    def to_dict(self):
        return {"role": self.role, "bias": self.bias, "confidence": self.confidence, "reasoning": self.reasoning}


class ResearchPlan:
    def __init__(self, direction: str, conviction: float, rationale: str, reports: list):
        self.direction = direction
        self.conviction = conviction
        self.rationale = rationale
        self.reports = reports


class TradingSignal:
    def __init__(self, signal: str, entry: float, stop_loss: float, take_profit: float,
                 lot_size: float, reason: str, confidence: int):
        self.signal = signal
        self.entry = entry
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.lot_size = lot_size
        self.reason = reason
        self.confidence = confidence


def _call_llm_json(prompt: str, schema: Optional[Type] = None, temperature: float = 0.2) -> Optional[dict]:
    router = get_router()
    cache_key = make_cache_key(prompt, "debate", temperature)
    cached = get_cached_response(cache_key)
    if cached:
        try:
            data = json.loads(cached)
            if schema:
                logger.info(f"Cache hit for {schema.__name__}")
                return schema.model_validate(data).model_dump()
            logger.info("Cache hit (no schema)")
            return data
        except Exception:
            pass
    result = router.generate(prompt=prompt, schema=schema, temperature=temperature, max_tokens=512)
    if result:
        if schema and hasattr(result, 'model_dump'):
            set_cached_response(cache_key, result.model_dump_json(), "debate", temperature)
            return result.model_dump()
        elif isinstance(result, dict):
            set_cached_response(cache_key, json.dumps(result), "debate", temperature)
            return result
    return None


def fundamentals_analyst(summary: dict) -> AnalystReport:
    prompt = (
        f"You are a Fundamentals Analyst. Analyze this market data:\n"
        f"Symbol: {summary.get('symbol', 'UNKNOWN')}\n"
        f"Price: {summary.get('current_price', 0)}\n"
        f"Trend: {summary.get('trend', 'NEUTRAL')}\n"
        f"RSI: {summary.get('rsi', 50)} | MACD: {summary.get('macd_cross', 'NEUTRAL')}\n"
        f"Determine bias (BULLISH/BEARISH/NEUTRAL), confidence (0-100), and 1-sentence reasoning."
    )
    result = _call_llm_json(prompt, None, temperature=0.2)
    if result:
        return AnalystReport(
            role="FundamentalsAnalyst",
            bias=result.get("bias", "NEUTRAL"),
            confidence=result.get("confidence", 50),
            reasoning=result.get("reasoning", "No analysis")
        )
    return AnalystReport("FundamentalsAnalyst", "NEUTRAL", 50, "LLM unavailable — neutral stance")


def sentiment_analyst(fear_greed: dict, news: dict) -> AnalystReport:
    fg = fear_greed.get("fear_greed", {}) if fear_greed else {}
    news_impact = news.get("impact", {}) if news else {}
    value = fg.get("value", 50)
    impact = news_impact.get("overall_impact", "LOW")
    bias = "BULLISH" if value > 55 and impact in ("LOW", "MEDIUM") else "BEARISH" if value < 45 else "NEUTRAL"
    return AnalystReport(
        role="SentimentAnalyst",
        bias=bias,
        confidence=abs(value - 50) + (10 if impact == "HIGH" else 0),
        reasoning=f"Fear/Greed={value}/100, News impact={impact}"
    )


def news_analyst(news: dict) -> AnalystReport:
    if not news:
        return AnalystReport("NewsAnalyst", "NEUTRAL", 50, "No news data")
    impact = news.get("impact", {})
    safe = impact.get("safe_to_trade", True)
    reason = impact.get("reason", "")
    bias = "NEUTRAL" if safe else "BEARISH"
    return AnalystReport("NewsAnalyst", bias, 60 if not safe else 40, reason)


def technical_analyst(summary: dict) -> AnalystReport:
    rsi = summary.get("rsi", 50)
    macd = summary.get("macd_cross", "NEUTRAL")
    trend = summary.get("trend", "NEUTRAL")
    bb_pos = summary.get("bb_position", "MIDDLE")

    if rsi < 30 and trend == "UP":
        return AnalystReport("TechnicalAnalyst", "BULLISH", 75, f"Oversold bounce (RSI={rsi})")
    elif rsi > 70 and trend == "DOWN":
        return AnalystReport("TechnicalAnalyst", "BEARISH", 75, f"Overbought rejection (RSI={rsi})")
    elif macd == "BULLISH" and trend == "UP":
        return AnalystReport("TechnicalAnalyst", "BULLISH", 70, f"MACD bullish + uptrend")
    elif macd == "BEARISH" and trend == "DOWN":
        return AnalystReport("TechnicalAnalyst", "BEARISH", 70, f"MACD bearish + downtrend")
    return AnalystReport("TechnicalAnalyst", "NEUTRAL", 40, "No strong technical signal")


def research_manager(reports: list[AnalystReport]) -> ResearchPlan:
    bullish = sum(r.confidence for r in reports if r.bias == "BULLISH")
    bearish = sum(r.confidence for r in reports if r.bias == "BEARISH")
    neutral = sum(r.confidence for r in reports if r.bias == "NEUTRAL")

    if bullish > bearish and bullish > neutral:
        direction = "BUY"
        conviction = min(bullish / (bullish + bearish + 1), 0.95)
    elif bearish > bullish and bearish > neutral:
        direction = "SELL"
        conviction = min(bearish / (bullish + bearish + 1), 0.95)
    else:
        direction = "HOLD"
        conviction = 0.3

    rationale = f"Bullish={bullish:.0f} Bearish={bearish:.0f} Neutral={neutral:.0f}"
    return ResearchPlan(direction, conviction, rationale, reports)


def trader(plan: ResearchPlan, summary: dict) -> Optional[TradingSignal]:
    if plan.direction == "HOLD":
        return None

    price = summary.get("current_price", 0)
    atr = summary.get("atr", 0.001)
    confidence = int(plan.conviction * 100)

    if plan.direction == "BUY":
        sl = round(price - atr * 3.0, 5)
        tp = round(price + atr * 5.0, 5)
    else:
        sl = round(price + atr * 3.0, 5)
        tp = round(price - atr * 5.0, 5)

    return TradingSignal(
        signal=plan.direction,
        entry=price,
        stop_loss=sl,
        take_profit=tp,
        lot_size=0.01,
        reason=plan.rationale,
        confidence=confidence
    )


def risk_veto(signal: TradingSignal, open_trades: int, max_trades: int) -> tuple[bool, str]:
    if open_trades >= max_trades:
        return False, f"Max trades reached ({open_trades}/{max_trades})"
    if signal.confidence < 50:
        return False, f"Confidence too low ({signal.confidence}%)"
    return True, "Risk check passed"


def portfolio_manager(signal: TradingSignal, correlation_ok: bool) -> tuple[bool, str]:
    if not correlation_ok:
        return False, "Correlation check failed"
    return True, "Portfolio check passed"


def run_debate(summary: dict, session_data: dict, fear_greed: dict, news: dict,
               open_trades: int, max_trades: int, correlation_ok: bool = True) -> Optional[TradingSignal]:
    logger.info("Starting multi-agent debate...")

    fa = fundamentals_analyst(summary)
    logger.info(f"Fundamentals: {fa.bias} ({fa.confidence})")

    sa = sentiment_analyst(fear_greed, news)
    logger.info(f"Sentiment: {sa.bias} ({sa.confidence})")

    na = news_analyst(news)
    logger.info(f"News: {na.bias} ({na.confidence})")

    ta = technical_analyst(summary)
    logger.info(f"Technical: {ta.bias} ({ta.confidence})")

    plan = research_manager([fa, sa, na, ta])
    logger.info(f"Research plan: {plan.direction} (conviction={plan.conviction:.2f})")

    if plan.direction == "HOLD":
        logger.info("Debate result: HOLD — no trade")
        return None

    sig = trader(plan, summary)
    if sig is None:
        return None

    veto_ok, veto_msg = risk_veto(sig, open_trades, max_trades)
    if not veto_ok:
        logger.info(f"Risk veto: {veto_msg}")
        return None

    pm_ok, pm_msg = portfolio_manager(sig, correlation_ok)
    if not pm_ok:
        logger.info(f"Portfolio veto: {pm_msg}")
        return None

    logger.info(f"Debate approved: {sig.signal} @ {sig.entry} (conf={sig.confidence})")
    return sig
