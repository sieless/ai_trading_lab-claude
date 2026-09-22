"""
ORB (Opening Range Breakout) Strategy for XAUUSD - 5 Minute Timeframe
=====================================================================
- Defines Opening Range (first 30 min of session)
- Identifies major structures (PDH/PDL, VWAP, round numbers)
- Generates BUY/SELL signals on breakout with confirmation
- Uses major structures for SL/TP placement
- Confirms with Break of Structure (BOS) and Candle Range Theory (CRT)
"""

import MetaTrader5 as mt5
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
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
class ORBRange:
    """Opening Range definition"""
    high: float
    low: float
    open_time: datetime
    close_time: datetime
    is_valid: bool = False


@dataclass
class MajorStructure:
    """Major support/resistance structure"""
    level: float
    structure_type: str  # 'resistance', 'support', 'vwap', 'round_number'
    source: str  # 'pdh', 'pdl', 'orb', 'vwap', 'round'
    strength: int  # 1-10, higher = stronger


@dataclass
class ORBSignal:
    """ORB trading signal"""
    symbol: str
    signal: str  # 'BUY', 'SELL', 'HOLD'
    confidence: int
    entry: float
    stop_loss: float
    take_profit: float
    reason: str
    orb_range: Optional[ORBRange]
    structures_used: List[MajorStructure]


class ORBStrategy:
    """
    Opening Range Breakout Strategy for XAUUSD 5min
    
    Rules:
    1. Define Opening Range (first 30 min of London/NY session)
    2. Wait for breakout above ORB High (BUY) or below ORB Low (SELL)
    3. Confirm with candle close beyond ORB level
    4. Use major structures for SL/TP
    5. Skip if spread is too wide or structures conflict
    """
    
    def __init__(self):
        self.name = "orb_breakout"
        self.orb_minutes = 30  # Opening range duration
        self.min_breakout_pips = 5  # Minimum breakout distance
        self.max_spread_points = 20  # Skip if spread > 20 points
        self.confirmation_candles = 1  # Wait for N candles to confirm

        # XAUUSD specific settings
        self.pip_value = 0.01  # 1 pip = 0.01 for XAUUSD
        self.min_rr_ratio = 1.5  # Minimum risk-reward ratio

        # BOS and CRT detectors
        self.structure_detector = StructureDetector()
        self.crt_detector = CRTDetector()
        
    def generate(self, summary: dict) -> Optional[dict]:
        """
        Generate ORB signal based on market data
        
        Args:
            summary: Dict with symbol, current_price, bid, ask, spread, 
                     session info, timeframe, etc.
        """
        symbol = summary.get("symbol", "XAUUSD")
        
        # Only trade XAUUSD
        if "XAU" not in symbol:
            return None
            
        current_price = summary.get("current_price", 0)
        bid = summary.get("bid", 0)
        ask = summary.get("ask", 0)
        spread = summary.get("spread", 0)
        
        if current_price <= 0 or bid <= 0 or ask <= 0:
            return None
            
        # Check spread limit
        if spread > self.max_spread_points:
            logger.info(f"[ORB] Spread {spread} > {self.max_spread_points} - skipping")
            return None
            
        # Get current time and session info
        now = datetime.now()
        session = summary.get("session", "UNKNOWN")
        
        # Calculate ORB levels
        orb_range = self._calculate_orb(symbol, now, session)
        if not orb_range or not orb_range.is_valid:
            logger.info(f"[ORB] No valid ORB range for {symbol}")
            return None
            
        # Get major structures
        structures = self._get_major_structures(symbol, current_price, now)
        
        # Check for breakout
        signal = self._check_breakout(
            symbol=symbol,
            current_price=current_price,
            bid=bid,
            ask=ask,
            orb_range=orb_range,
            structures=structures
        )

        # Add BOS and CRT confirmation to signal
        if signal:
            signal = self._confirm_with_bos_crt(signal, symbol, current_price, summary)

            # Add lot sizing to signal
            lot_info = calculate_lot_size(signal)
            signal["lot_size"] = lot_info["lot_size"]
            signal["lot_info"] = lot_info

        return signal
        
    def _calculate_orb(self, symbol: str, now: datetime, session: str) -> Optional[ORBRange]:
        """
        Calculate Opening Range for current session
        
        ORB is defined as the high and low of the first 30 minutes
        of the active trading session (London or New York)
        """
        # Define session start times (GMT)
        london_start = 8  # 8:00 GMT
        ny_start = 13     # 13:00 GMT
        
        current_hour = now.hour
        current_minute = now.minute
        
        # Determine which session we're in
        if london_start <= current_hour < ny_start:
            session_start_hour = london_start
            session_name = "LONDON"
        elif ny_start <= current_hour < 22:
            session_start_hour = ny_start
            session_name = "NEWYORK"
        else:
            # Outside major sessions - use previous session
            if current_hour < london_start:
                session_start_hour = ny_start - 24  # Previous day NY
                session_name = "NEWYORK_PREV"
            else:
                session_start_hour = london_start
                session_name = "LONDON_PREV"
                
        # Calculate ORB window
        orb_start = now.replace(
            hour=session_start_hour % 24,
            minute=0,
            second=0,
            microsecond=0
        )
        orb_end = orb_start + timedelta(minutes=self.orb_minutes)
        
        # Check if we're still in ORB period
        if now < orb_end:
            logger.info(f"[ORB] Still in ORB period ({session_name}), waiting...")
            return None
            
        # Get historical data for ORB calculation
        # Request 5-minute candles from session start to now
        from_time = orb_start
        to_time = now
        
        rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M5, from_time, to_time)
        
        if rates is None or len(rates) < 2:
            logger.warning(f"[ORB] Insufficient data for ORB calculation")
            return None
            
        # Filter candles within ORB period
        orb_candles = []
        for rate in rates:
            candle_time = datetime.fromtimestamp(rate['time'])
            if orb_start <= candle_time <= orb_end:
                orb_candles.append(rate)
                
        if not orb_candles:
            logger.warning(f"[ORB] No candles found in ORB period")
            return None
            
        # Calculate ORB high and low
        orb_high = max(c['high'] for c in orb_candles)
        orb_low = min(c['low'] for c in orb_candles)
        
        orb_range = ORBRange(
            high=orb_high,
            low=orb_low,
            open_time=orb_start,
            close_time=orb_end,
            is_valid=True
        )
        
        logger.info(f"[ORB] {session_name} ORB: High={orb_high:.2f}, Low={orb_low:.2f}")
        
        return orb_range
        
    def _get_major_structures(self, symbol: str, current_price: float, now: datetime) -> List[MajorStructure]:
        """
        Identify major support/resistance structures
        
        Structures:
        1. Previous Day High/Low (PDH/PDL)
        2. Previous Session ORB
        3. VWAP (Volume Weighted Average Price)
        4. Round Numbers (psychological levels)
        """
        structures = []
        
        # 1. Previous Day High/Low
        pdh_pdl = self._get_pdh_pdl(symbol, now)
        if pdh_pdl:
            structures.extend(pdh_pdl)
            
        # 2. VWAP
        vwap = self._get_vwap(symbol, now)
        if vwap:
            structures.append(vwap)
            
        # 3. Round Numbers
        round_numbers = self._get_round_numbers(current_price)
        structures.extend(round_numbers)
        
        # Sort by distance from current price
        structures.sort(key=lambda s: abs(s.level - current_price))
        
        return structures
        
    def _get_pdh_pdl(self, symbol: str, now: datetime) -> List[MajorStructure]:
        """Get Previous Day High and Low"""
        structures = []
        
        # Get daily data
        rates = mt5.copy_rates_range(
            symbol,
            mt5.TIMEFRAME_D1,
            now - timedelta(days=10),
            now
        )
        
        if rates is None or len(rates) < 2:
            return structures
            
        # Previous day (second to last candle)
        prev_day = rates[-2]
        
        structures.append(MajorStructure(
            level=prev_day['high'],
            structure_type='resistance',
            source='pdh',
            strength=8
        ))
        
        structures.append(MajorStructure(
            level=prev_day['low'],
            structure_type='support',
            source='pdl',
            strength=8
        ))
        
        return structures
        
    def _get_vwap(self, symbol: str, now: datetime) -> Optional[MajorStructure]:
        """Calculate VWAP (Volume Weighted Average Price)"""
        # Get today's data
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        rates = mt5.copy_rates_range(
            symbol,
            mt5.TIMEFRAME_M5,
            today_start,
            now
        )
        
        if rates is None or len(rates) < 1:
            return None
            
        # Calculate VWAP
        total_volume = 0
        total_price_volume = 0
        
        for rate in rates:
            typical_price = (rate['high'] + rate['low'] + rate['close']) / 3
            volume = rate['tick_volume']
            total_price_volume += typical_price * volume
            total_volume += volume
            
        if total_volume == 0:
            return None
            
        vwap = total_price_volume / total_volume
        
        return MajorStructure(
            level=vwap,
            structure_type='support' if vwap < rates[-1]['close'] else 'resistance',
            source='vwap',
            strength=7
        )
        
    def _get_round_numbers(self, current_price: float) -> List[MajorStructure]:
        """Get nearby round numbers (psychological levels)"""
        structures = []
        
        # XAUUSD round numbers every 50 pips (0.50)
        round_interval = 50.0  # Every $50
        
        # Find nearest round numbers
        base = int(current_price / round_interval) * round_interval
        
        for offset in [-2, -1, 0, 1, 2]:
            level = base + (offset * round_interval)
            if abs(level - current_price) < 100:  # Within 100 pips
                sr_type = 'resistance' if level > current_price else 'support'
                structures.append(MajorStructure(
                    level=level,
                    structure_type=sr_type,
                    source='round',
                    strength=5
                ))
                
        return structures
        
    def _check_breakout(
        self,
        symbol: str,
        current_price: float,
        bid: float,
        ask: float,
        orb_range: ORBRange,
        structures: List[MajorStructure]
    ) -> Optional[dict]:
        """
        Check for ORB breakout with confirmation
        
        Rules:
        1. Price must break above ORB High (BUY) or below ORB Low (SELL)
        2. Breakout must be by minimum pips
        3. Check for structure conflicts
        4. Calculate SL/TP based on structures
        """
        orb_high = orb_range.high
        orb_low = orb_range.low
        orb_mid = (orb_high + orb_low) / 2
        orb_range_size = orb_high - orb_low
        
        # Minimum breakout distance in price
        min_breakout = self.min_breakout_pips * self.pip_value  # Convert XAUUSD pips to price
        
        # Check for BUY breakout
        if current_price > orb_high + min_breakout:
            # Check for resistance conflicts
            resistance_above = [s for s in structures 
                              if s.level > current_price and s.structure_type == 'resistance']
            
            if resistance_above:
                nearest_resistance = resistance_above[0].level
                # Skip if resistance is too close (< 1:1 RR)
                if (nearest_resistance - current_price) < orb_range_size:
                    logger.info(f"[ORB] Resistance at {nearest_resistance:.2f} too close - skipping BUY")
                    return None
                    
            # Calculate SL/TP
            stop_loss = orb_low - (self.pip_value * 10)  # Below ORB low + buffer
            base_tp = current_price + (orb_range_size * 2)  # 2x ORB range

            # Apply session TP multiplier
            session = summary.get("session", "UNKNOWN")
            tp_mult = get_session_tp_multiplier(session)
            take_profit = current_price + ((base_tp - current_price) * tp_mult)

            # Check for support below for SL placement
            support_below = [s for s in structures
                           if s.level < stop_loss and s.structure_type == 'support']
            if support_below:
                # Use structure as SL instead
                stop_loss = support_below[0].level - (self.pip_value * 10)

            # Calculate risk-reward
            risk = current_price - stop_loss
            reward = take_profit - current_price
            rr_ratio = reward / risk if risk > 0 else 0
            
            if rr_ratio < self.min_rr_ratio:
                logger.info(f"[ORB] R:R {rr_ratio:.2f} < {self.min_rr_ratio} - skipping BUY")
                return None
                
            confidence = self._calculate_confidence(
                breakout_direction="BUY",
                breakout_distance=current_price - orb_high,
                orb_range_size=orb_range_size,
                structures=resistance_above,
                rr_ratio=rr_ratio
            )
            
            return {
                "symbol": symbol,
                "signal": "BUY",
                "confidence": confidence,
                "entry": current_price,
                "stop_loss": round(stop_loss, 2),
                "take_profit": round(take_profit, 2),
                "reason": f"ORB breakout BUY: {current_price:.2f} > {orb_high:.2f} (ORB High)",
                "orb_range": {
                    "high": orb_high,
                    "low": orb_low,
                    "size": orb_range_size
                },
                "rr_ratio": rr_ratio,
                "burst_count": 1,
                "strategy": self.name,
                "session": summary.get("session", "UNKNOWN"),
            }
            
        # Check for SELL breakout
        elif current_price < orb_low - min_breakout:
            # Check for support conflicts
            support_below = [s for s in structures 
                           if s.level < current_price and s.structure_type == 'support']
            
            if support_below:
                nearest_support = support_below[0].level
                # Skip if support is too close (< 1:1 RR)
                if (current_price - nearest_support) < orb_range_size:
                    logger.info(f"[ORB] Support at {nearest_support:.2f} too close - skipping SELL")
                    return None
                    
            # Calculate SL/TP
            stop_loss = orb_high + (self.pip_value * 10)  # Above ORB high + buffer
            base_tp = current_price - (orb_range_size * 2)  # 2x ORB range

            # Apply session TP multiplier
            session = summary.get("session", "UNKNOWN")
            tp_mult = get_session_tp_multiplier(session)
            take_profit = current_price - ((current_price - base_tp) * tp_mult)

            # Check for resistance above for SL placement
            resistance_above = [s for s in structures
                              if s.level > stop_loss and s.structure_type == 'resistance']
            if resistance_above:
                # Use structure as SL instead
                stop_loss = resistance_above[0].level + (self.pip_value * 10)

            # Calculate risk-reward
            risk = stop_loss - current_price
            reward = current_price - take_profit
            rr_ratio = reward / risk if risk > 0 else 0
            
            if rr_ratio < self.min_rr_ratio:
                logger.info(f"[ORB] R:R {rr_ratio:.2f} < {self.min_rr_ratio} - skipping SELL")
                return None
                
            confidence = self._calculate_confidence(
                breakout_direction="SELL",
                breakout_distance=orb_low - current_price,
                orb_range_size=orb_range_size,
                structures=support_below,
                rr_ratio=rr_ratio
            )
            
            return {
                "symbol": symbol,
                "signal": "SELL",
                "confidence": confidence,
                "entry": current_price,
                "stop_loss": round(stop_loss, 2),
                "take_profit": round(take_profit, 2),
                "reason": f"ORB breakout SELL: {current_price:.2f} < {orb_low:.2f} (ORB Low)",
                "orb_range": {
                    "high": orb_high,
                    "low": orb_low,
                    "size": orb_range_size
                },
                "rr_ratio": rr_ratio,
                "burst_count": 1,
                "strategy": self.name,
                "session": summary.get("session", "UNKNOWN"),
            }
            
        # No breakout
        return None

    def _confirm_with_bos_crt(self, signal: dict, symbol: str, current_price: float, summary: dict) -> dict:
        """
        Confirm ORB signal with Break of Structure (BOS) and Candle Range Theory (CRT).

        - If BOS confirms signal direction: +10 confidence
        - If BOS conflicts: -10 confidence
        - If CRT confirms signal direction: +5 confidence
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
                # BOS confirms signal direction
                signal["confidence"] = min(95, original_confidence + 10)
                signal["bos_confirmation"] = True
                signal["reason"] += f" + BOS {bos.direction} ({bos.description})"
                logger.info(f"[ORB] BOS confirms {direction}: +10 confidence")
            else:
                # BOS conflicts with signal direction
                signal["confidence"] = max(50, original_confidence - 10)
                signal["bos_confirmation"] = False
                signal["reason"] += f" - BOS conflict ({bos.direction})"
                logger.info(f"[ORB] BOS conflicts with {direction}: -10 confidence")

        # Get CRT confirmation
        crt = self.crt_detector.get_crt_from_mt5(symbol)
        if crt:
            if (direction == "BUY" and crt.signal == "BUY") or \
               (direction == "SELL" and crt.signal == "SELL"):
                # CRT confirms signal direction
                signal["confidence"] = min(95, signal.get("confidence", original_confidence) + 5)
                signal["crt_confirmation"] = True
                signal["reason"] += f" + CRT {crt.signal}"
                logger.info(f"[ORB] CRT confirms {direction}: +5 confidence")
            else:
                signal["crt_confirmation"] = False
                logger.info(f"[ORB] CRT does not confirm {direction}")

        return signal

    def _calculate_confidence(
        self,
        breakout_direction: str,
        breakout_distance: float,
        orb_range_size: float,
        structures: List[MajorStructure],
        rr_ratio: float
    ) -> int:
        """
        Calculate confidence score for ORB signal
        
        Factors:
        - Breakout distance (larger = higher confidence)
        - ORB range size (optimal size = higher confidence)
        - Structure conflicts (fewer = higher confidence)
        - Risk-reward ratio (higher = higher confidence)
        """
        base_confidence = 60
        
        # Breakout distance factor
        distance_ratio = breakout_distance / orb_range_size if orb_range_size > 0 else 0
        if distance_ratio > 0.5:
            base_confidence += 10
        elif distance_ratio > 0.3:
            base_confidence += 5
            
        # Structure conflict factor
        if len(structures) == 0:
            base_confidence += 10  # No conflicts
        elif len(structures) > 2:
            base_confidence -= 10  # Many conflicts
            
        # Risk-reward factor
        if rr_ratio >= 2.0:
            base_confidence += 10
        elif rr_ratio >= 1.5:
            base_confidence += 5
            
        # Cap confidence
        return min(max(base_confidence, 50), 90)
