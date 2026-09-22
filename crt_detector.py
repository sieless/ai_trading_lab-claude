"""
Candle Range Theory (CRT) Detection Module
===========================================
Identifies accumulation and expansion candles:
- Range candle: Small body relative to range (body < 30% of range)
- Expansion candle: Large body relative to range (body > 70% of range)
- CRT signal: Range candle followed by expansion candle = directional breakout
"""

import MetaTrader5 as mt5
import logging
from datetime import datetime, timedelta
from typing import List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CandleRange:
    """Candle range analysis"""
    is_range: bool
    is_expansion: bool
    body_ratio: float  # body / range
    body_size: float
    range_size: float
    direction: str  # 'BULLISH', 'BEARISH', 'DOJI'


@dataclass
class CRTSignal:
    """Candle Range Theory signal"""
    signal: str  # 'BUY' or 'SELL'
    confidence: int  # 1-100
    pattern: str
    range_candle_index: int
    expansion_candle_index: int
    description: str


class CRTDetector:
    """
    Detects Candle Range Theory patterns.

    CRT identifies accumulation (range) candles followed by expansion candles,
    which signal directional breakouts.
    """

    def __init__(self):
        self.range_threshold = 0.3  # Body < 30% of range = range candle
        self.expansion_threshold = 0.7  # Body > 70% of range = expansion candle

    def analyze_candle(self, candle: dict) -> CandleRange:
        """
        Analyze a single candle for range/expansion characteristics.

        Args:
            candle: dict with 'open', 'high', 'low', 'close'

        Returns:
            CandleRange analysis
        """
        open_price = candle['open']
        high = candle['high']
        low = candle['low']
        close = candle['close']

        body_size = abs(close - open_price)
        range_size = high - low

        if range_size <= 0:
            return CandleRange(
                is_range=False,
                is_expansion=False,
                body_ratio=0,
                body_size=body_size,
                range_size=range_size,
                direction='DOJI'
            )

        body_ratio = body_size / range_size

        # Determine direction
        if close > open_price:
            direction = 'BULLISH'
        elif close < open_price:
            direction = 'BEARISH'
        else:
            direction = 'DOJI'

        return CandleRange(
            is_range=body_ratio < self.range_threshold,
            is_expansion=body_ratio > self.expansion_threshold,
            body_ratio=body_ratio,
            body_size=body_size,
            range_size=range_size,
            direction=direction
        )

    def detect_crt_signal(self, candles: List[dict]) -> Optional[CRTSignal]:
        """
        Detect CRT pattern: Range candle followed by expansion candle.

        Args:
            candles: List of candle dicts with 'open', 'high', 'low', 'close', 'time'

        Returns:
            CRTSignal if pattern detected, None otherwise
        """
        if len(candles) < 2:
            return None

        # Analyze last two candles
        prev_candle = candles[-2]
        curr_candle = candles[-1]

        prev_analysis = self.analyze_candle(prev_candle)
        curr_analysis = self.analyze_candle(curr_candle)

        # CRT pattern: Range candle followed by expansion candle
        if prev_analysis.is_range and curr_analysis.is_expansion:
            # Determine signal direction based on expansion candle
            if curr_analysis.direction == 'BULLISH':
                signal = 'BUY'
                confidence = min(80, 60 + int(curr_analysis.body_ratio * 30))
            elif curr_analysis.direction == 'BEARISH':
                signal = 'SELL'
                confidence = min(80, 60 + int(curr_analysis.body_ratio * 30))
            else:
                return None

            return CRTSignal(
                signal=signal,
                confidence=confidence,
                pattern='CRT_breakout',
                range_candle_index=len(candles) - 2,
                expansion_candle_index=len(candles) - 1,
                description=f"CRT {signal}: Range candle (body {prev_analysis.body_ratio:.1%}) followed by expansion candle (body {curr_analysis.body_ratio:.1%})"
            )

        return None

    def detect_crt_sequence(self, candles: List[dict], min_range_candles: int = 1) -> Optional[CRTSignal]:
        """
        Detect CRT sequence with multiple range candles before expansion.

        Args:
            candles: List of candle dicts
            min_range_candles: Minimum number of consecutive range candles before expansion

        Returns:
            CRTSignal if pattern detected, None otherwise
        """
        if len(candles) < min_range_candles + 1:
            return None

        # Check for consecutive range candles before the last candle
        range_count = 0
        for i in range(max(0, len(candles) - min_range_candles - 1), len(candles) - 1):
            analysis = self.analyze_candle(candles[i])
            if analysis.is_range:
                range_count += 1
            else:
                range_count = 0

        if range_count < min_range_candles:
            return None

        # Check if last candle is expansion
        last_analysis = self.analyze_candle(candles[-1])
        if not last_analysis.is_expansion:
            return None

        # Determine signal
        if last_analysis.direction == 'BULLISH':
            signal = 'BUY'
        elif last_analysis.direction == 'BEARISH':
            signal = 'SELL'
        else:
            return None

        confidence = min(85, 60 + (range_count * 5) + int(last_analysis.body_ratio * 20))

        return CRTSignal(
            signal=signal,
            confidence=confidence,
            pattern=f'CRT_accumulation_{range_count}',
            range_candle_index=len(candles) - range_count - 1,
            expansion_candle_index=len(candles) - 1,
            description=f"CRT {signal}: {range_count} accumulation candles followed by expansion"
        )

    def get_crt_from_mt5(self, symbol: str, timeframe=None, num_candles: int = 5) -> Optional[CRTSignal]:
        """
        Get CRT signal directly from MT5 candle data.

        Args:
            symbol: Trading symbol
            timeframe: MT5 timeframe (default M5)
            num_candles: Number of candles to analyze

        Returns:
            CRTSignal if detected, None otherwise
        """
        if timeframe is None:
            timeframe = mt5.TIMEFRAME_M5

        from_time = datetime.now() - timedelta(hours=1)
        to_time = datetime.now()

        rates = mt5.copy_rates_range(symbol, timeframe, from_time, to_time)

        if rates is None or len(rates) < num_candles:
            return None

        # Convert to candle dicts
        candles = []
        for rate in rates[-num_candles:]:
            candles.append({
                'open': rate['open'],
                'high': rate['high'],
                'low': rate['low'],
                'close': rate['close'],
                'time': datetime.fromtimestamp(rate['time'])
            })

        return self.detect_crt_signal(candles)
