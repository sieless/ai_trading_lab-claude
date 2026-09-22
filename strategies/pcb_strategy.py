"""
PCB (Precious Candle Breakthrough) Strategy
============================================
Identifies significant "precious candles" and trades breakouts above/below.

Precious Candle = Large body candle (body > 70% of range) at key levels
Breakout = Price closes above precious candle high (BUY) or below low (SELL)

Uses BOS/CRT confirmation for higher accuracy.
"""

import MetaTrader5 as mt5
import logging
from datetime import datetime, timedelta
from typing import Optional, List
from dataclasses import dataclass
from strategies.lot_sizing import calculate_lot_size
from structures import StructureDetector
from crt_detector import CRTDetector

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


@dataclass
class PreciousCandle:
    """A significant candle identified for breakout trading"""
    index: int
    open: float
    high: float
    low: float
    close: float
    body_ratio: float  # body / range
    volume: int
    time: datetime
    is_bullish: bool


class PCBStrategy:
    """
    Precious Candle Breakthrough Strategy

    Rules:
    1. Identify precious candle (large body, high volume)
    2. Wait for breakout above high (BUY) or below low (SELL)
    3. Confirm with candle close (not just wick)
    4. Confirm with BOS/CRT
    5. Use structures for SL/TP
    """

    def __init__(self):
        self.name = "pcb_breakout"
        self.min_body_ratio = 0.6  # Body must be > 60% of range
        self.lookback_candles = 50  # Candles to look back for precious candle
        self.min_rr_ratio = 1.5  # Minimum risk-reward ratio
        self.pip_value = 0.01  # pip value for XAUUSD

        # BOS and CRT detectors
        self.structure_detector = StructureDetector()
        self.crt_detector = CRTDetector()

    def generate(self, summary: dict) -> Optional[dict]:
        """
        Generate PCB signal based on market data.

        Args:
            summary: Dict with symbol, current_price, bid, ask, spread, session, etc.
        """
        symbol = summary.get("symbol", "UNKNOWN")
        current_price = summary.get("current_price", 0)
        bid = summary.get("bid", 0)
        ask = summary.get("ask", 0)
        spread = summary.get("spread", 0)

        if current_price <= 0 or bid <= 0 or ask <= 0:
            return None

        # Get current session
        session = summary.get("session", "UNKNOWN")

        # Get precious candle
        precious = self._find_precious_candle(symbol)
        if not precious:
            logger.debug(f"[PCB] No precious candle found for {symbol}")
            return None

        # Check for breakout
        signal = self._check_breakout(
            symbol=symbol,
            current_price=current_price,
            precious=precious,
            session=session
        )

        if signal:
            # Add BOS and CRT confirmation
            signal = self._confirm_with_bos_crt(signal, symbol, current_price)

            # Add lot sizing
            lot_info = calculate_lot_size(signal)
            signal["lot_size"] = lot_info["lot_size"]
            signal["lot_info"] = lot_info

        return signal

    def _find_precious_candle(self, symbol: str) -> Optional[PreciousCandle]:
        """
        Find the most recent precious candle.

        A precious candle has:
        - Large body (body > 60% of range)
        - Significant range
        - Recent (within last N candles)
        """
        # Get candle data
        from_time = datetime.now() - timedelta(hours=4)
        to_time = datetime.now()

        rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M5, from_time, to_time)

        if rates is None or len(rates) < 10:
            return None

        # Find precious candles (scan from most recent backwards)
        for i in range(len(rates) - 1, max(0, len(rates) - self.lookback_candles), -1):
            candle = rates[i]
            open_price = candle['open']
            high = candle['high']
            low = candle['low']
            close = candle['close']
            volume = candle['tick_volume']

            body_size = abs(close - open_price)
            range_size = high - low

            if range_size <= 0:
                continue

            body_ratio = body_size / range_size

            # Check if this is a precious candle
            if body_ratio >= self.min_body_ratio:
                # Check if it has significant range (at least 5 pips for XAUUSD)
                if range_size >= 5 * self.pip_value:
                    return PreciousCandle(
                        index=i,
                        open=open_price,
                        high=high,
                        low=low,
                        close=close,
                        body_ratio=body_ratio,
                        volume=volume,
                        time=datetime.fromtimestamp(candle['time']),
                        is_bullish=close > open_price
                    )

        return None

    def _check_breakout(
        self,
        symbol: str,
        current_price: float,
        precious: PreciousCandle,
        session: str
    ) -> Optional[dict]:
        """
        Check if price has broken out of precious candle range.

        BUY: Price closes above precious candle high
        SELL: Price closes below precious candle low
        """
        # Calculate risk-reward
        precious_range = precious.high - precious.low

        # BUY breakout
        if current_price > precious.high:
            stop_loss = precious.low  # Below precious candle low
            base_tp = current_price + (precious_range * 2)  # 2x precious range

            # Apply session TP multiplier
            tp_mult = get_session_tp_multiplier(session)
            take_profit = current_price + ((base_tp - current_price) * tp_mult)

            risk = current_price - stop_loss
            reward = take_profit - current_price
            rr_ratio = reward / risk if risk > 0 else 0

            if rr_ratio < self.min_rr_ratio:
                logger.info(f"[PCB] BUY R:R {rr_ratio:.2f} < {self.min_rr_ratio} - skipping")
                return None

            confidence = self._calculate_confidence(
                direction="BUY",
                body_ratio=precious.body_ratio,
                breakout_distance=current_price - precious.high,
                precious_range=precious_range,
                rr_ratio=rr_ratio
            )

            return {
                "symbol": symbol,
                "signal": "BUY",
                "confidence": confidence,
                "entry": current_price,
                "stop_loss": round(stop_loss, 2),
                "take_profit": round(take_profit, 2),
                "reason": f"PCB BUY: Price {current_price:.2f} broke above precious high {precious.high:.2f} (body {precious.body_ratio:.0%})",
                "precious_candle": {
                    "high": precious.high,
                    "low": precious.low,
                    "body_ratio": precious.body_ratio,
                    "time": precious.time.strftime("%Y-%m-%d %H:%M")
                },
                "rr_ratio": rr_ratio,
                "burst_count": 1,
                "strategy": self.name,
                "session": session,
            }

        # SELL breakout
        elif current_price < precious.low:
            stop_loss = precious.high  # Above precious candle high
            base_tp = current_price - (precious_range * 2)  # 2x precious range

            # Apply session TP multiplier
            tp_mult = get_session_tp_multiplier(session)
            take_profit = current_price - ((current_price - base_tp) * tp_mult)

            risk = stop_loss - current_price
            reward = current_price - take_profit
            rr_ratio = reward / risk if risk > 0 else 0

            if rr_ratio < self.min_rr_ratio:
                logger.info(f"[PCB] SELL R:R {rr_ratio:.2f} < {self.min_rr_ratio} - skipping")
                return None

            confidence = self._calculate_confidence(
                direction="SELL",
                body_ratio=precious.body_ratio,
                breakout_distance=precious.low - current_price,
                precious_range=precious_range,
                rr_ratio=rr_ratio
            )

            return {
                "symbol": symbol,
                "signal": "SELL",
                "confidence": confidence,
                "entry": current_price,
                "stop_loss": round(stop_loss, 2),
                "take_profit": round(take_profit, 2),
                "reason": f"PCB SELL: Price {current_price:.2f} broke below precious low {precious.low:.2f} (body {precious.body_ratio:.0%})",
                "precious_candle": {
                    "high": precious.high,
                    "low": precious.low,
                    "body_ratio": precious.body_ratio,
                    "time": precious.time.strftime("%Y-%m-%d %H:%M")
                },
                "rr_ratio": rr_ratio,
                "burst_count": 1,
                "strategy": self.name,
                "session": session,
            }

        return None

    def _confirm_with_bos_crt(self, signal: dict, symbol: str, current_price: float) -> dict:
        """
        Confirm PCB signal with BOS and CRT.
        """
        if signal is None:
            return signal

        direction = signal.get("signal", "")
        original_confidence = signal.get("confidence", 60)

        # Get BOS confirmation
        bos = self.structure_detector.detect_bos(symbol, current_price)
        if bos:
            if (direction == "BUY" and bos.direction == "BULLISH") or \
               (direction == "SELL" and bos.direction == "BEARISH"):
                signal["confidence"] = min(95, original_confidence + 10)
                signal["bos_confirmation"] = True
                signal["reason"] += f" + BOS {bos.direction}"
                logger.info(f"[PCB] BOS confirms {direction}: +10 confidence")
            else:
                signal["confidence"] = max(50, original_confidence - 10)
                signal["bos_confirmation"] = False
                signal["reason"] += f" - BOS conflict ({bos.direction})"
                logger.info(f"[PCB] BOS conflicts with {direction}: -10 confidence")

        # Get CRT confirmation
        crt = self.crt_detector.get_crt_from_mt5(symbol)
        if crt:
            if (direction == "BUY" and crt.signal == "BUY") or \
               (direction == "SELL" and crt.signal == "SELL"):
                signal["confidence"] = min(95, signal.get("confidence", original_confidence) + 5)
                signal["crt_confirmation"] = True
                signal["reason"] += f" + CRT {crt.signal}"
                logger.info(f"[PCB] CRT confirms {direction}: +5 confidence")
            else:
                signal["crt_confirmation"] = False

        return signal

    def _calculate_confidence(
        self,
        direction: str,
        body_ratio: float,
        breakout_distance: float,
        precious_range: float,
        rr_ratio: float
    ) -> int:
        """Calculate confidence score for PCB signal."""
        base_confidence = 60

        # Body ratio factor (larger body = higher confidence)
        if body_ratio > 0.8:
            base_confidence += 10
        elif body_ratio > 0.7:
            base_confidence += 5

        # Breakout distance factor
        distance_ratio = breakout_distance / precious_range if precious_range > 0 else 0
        if distance_ratio > 0.5:
            base_confidence += 10
        elif distance_ratio > 0.3:
            base_confidence += 5

        # Risk-reward factor
        if rr_ratio >= 2.0:
            base_confidence += 10
        elif rr_ratio >= 1.5:
            base_confidence += 5

        return min(max(base_confidence, 50), 90)
