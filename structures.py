"""
Major Structures Detection Module
==================================
Identifies key support/resistance levels for trading:
- Previous Day High/Low (PDH/PDL)
- Previous Session ORB levels
- VWAP (Volume Weighted Average Price)
- Round Numbers (psychological levels)
- Asian/London/NY session ranges
- Swing Points (swing highs/lows)
- Break of Structure (BOS)
- Change of Character (ChoCh)
"""

import MetaTrader5 as mt5
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SwingPoint:
    """Swing high or swing low point"""
    index: int
    price: float
    time: datetime
    swing_type: str  # 'swing_high' or 'swing_low'
    strength: int  # 1-10 based on lookback


@dataclass
class BOSSignal:
    """Break of Structure signal"""
    direction: str  # 'BULLISH' or 'BEARISH'
    strength: int  # 1-10
    breakout_level: float
    description: str


@dataclass
class ChoChSignal:
    """Change of Character signal"""
    direction: str  # 'BULLISH' or 'BEARISH'
    confidence: int  # 1-100
    previous_trend: str
    description: str


@dataclass
class Structure:
    """Single support/resistance structure"""
    level: float
    structure_type: str  # 'resistance', 'support'
    source: str  # 'pdh', 'pdl', 'vwap', 'round', 'session_high', 'session_low'
    strength: int  # 1-10, higher = stronger
    description: str = ""
    distance_from_price: float = 0.0


class StructureDetector:
    """
    Detects major market structures for XAUUSD
    
    Priority of structures (strongest first):
    1. Previous Day High/Low (PDH/PDL) - strength: 8-9
    2. VWAP - strength: 7
    3. Session Highs/Lows - strength: 6-7
    4. Round Numbers - strength: 5
    """
    
    def __init__(self):
        self.pip_value = 0.01  # XAUUSD pip value
        
    def detect_all(self, symbol: str, current_price: float, now: datetime) -> List[Structure]:
        """
        Detect all major structures for a symbol
        
        Returns structures sorted by distance from current price
        """
        structures = []
        
        # 1. Previous Day High/Low
        pdh_pdl = self.get_pdh_pdl(symbol, now)
        structures.extend(pdh_pdl)
        
        # 2. VWAP
        vwap = self.get_vwap(symbol, now)
        if vwap:
            structures.append(vwap)
            
        # 3. Round Numbers
        round_nums = self.get_round_numbers(current_price)
        structures.extend(round_nums)
        
        # 4. Session Ranges
        session_structures = self.get_session_structures(symbol, now)
        structures.extend(session_structures)
        
        # Calculate distance from current price
        for s in structures:
            s.distance_from_price = abs(s.level - current_price)
            
        # Sort by distance
        structures.sort(key=lambda s: s.distance_from_price)
        
        return structures
        
    def get_pdh_pdl(self, symbol: str, now: datetime) -> List[Structure]:
        """
        Get Previous Day High and Low
        
        These are strong levels where institutional orders cluster
        """
        structures = []
        
        # Get daily data (last 10 days)
        rates = mt5.copy_rates_range(
            symbol,
            mt5.TIMEFRAME_D1,
            now - timedelta(days=10),
            now
        )
        
        if rates is None or len(rates) < 2:
            logger.warning("[STRUCTURES] Could not get daily data for PDH/PDL")
            return structures
            
        # Previous day (second to last candle)
        prev_day = rates[-2]
        
        structures.append(Structure(
            level=prev_day['high'],
            structure_type='resistance',
            source='pdh',
            strength=9,
            description=f"Previous Day High ({datetime.fromtimestamp(prev_day['time']).strftime('%Y-%m-%d')})"
        ))
        
        structures.append(Structure(
            level=prev_day['low'],
            structure_type='support',
            source='pdl',
            strength=9,
            description=f"Previous Day Low ({datetime.fromtimestamp(prev_day['time']).strftime('%Y-%m-%d')})"
        ))
        
        # Also get 2-day ago levels for secondary structure
        if len(rates) >= 3:
            two_days_ago = rates[-3]
            structures.append(Structure(
                level=two_days_ago['high'],
                structure_type='resistance',
                source='pdh',
                strength=7,
                description=f"2-Day High ({datetime.fromtimestamp(two_days_ago['time']).strftime('%Y-%m-%d')})"
            ))
            structures.append(Structure(
                level=two_days_ago['low'],
                structure_type='support',
                source='pdl',
                strength=7,
                description=f"2-Day Low ({datetime.fromtimestamp(two_days_ago['time']).strftime('%Y-%m-%d')})"
            ))
            
        return structures
        
    def get_vwap(self, symbol: str, now: datetime) -> Optional[Structure]:
        """
        Calculate VWAP (Volume Weighted Average Price)
        
        VWAP is a key institutional benchmark level
        """
        # Get today's 5-minute data
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        rates = mt5.copy_rates_range(
            symbol,
            mt5.TIMEFRAME_M5,
            today_start,
            now
        )
        
        if rates is None or len(rates) < 1:
            logger.warning("[STRUCTURES] Could not get data for VWAP calculation")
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
        
        # Determine if VWAP is support or resistance based on current price
        current_close = rates[-1]['close']
        sr_type = 'support' if vwap < current_close else 'resistance'
        
        return Structure(
            level=vwap,
            structure_type=sr_type,
            source='vwap',
            strength=7,
            description=f"VWAP ({now.strftime('%Y-%m-%d')})"
        )
        
    def get_round_numbers(self, current_price: float) -> List[Structure]:
        """
        Get nearby round numbers (psychological levels)
        
        Round numbers act as magnet for price due to clustered orders
        """
        structures = []
        
        # XAUUSD round numbers every $50
        round_interval = 50.0
        
        # Find nearest round numbers
        base = int(current_price / round_interval) * round_interval
        
        for offset in range(-3, 4):  # 3 levels each side
            level = base + (offset * round_interval)
            
            # Skip if too far (more than 200 pips away)
            if abs(level - current_price) > 200:
                continue
                
            sr_type = 'resistance' if level > current_price else 'support'
            
            structures.append(Structure(
                level=level,
                structure_type=sr_type,
                source='round',
                strength=5,
                description=f"Round Number ${level:.0f}"
            ))
            
        return structures
        
    def get_session_structures(self, symbol: str, now: datetime) -> List[Structure]:
        """
        Get session-specific high/low structures
        
        Asian, London, and NY session ranges provide key levels
        """
        structures = []
        
        # Define session times (GMT)
        sessions = {
            'asian': (0, 8),      # 00:00 - 08:00 GMT
            'london': (8, 13),    # 08:00 - 13:00 GMT
            'newyork': (13, 22)   # 13:00 - 22:00 GMT
        }
        
        current_hour = now.hour
        
        # Get 5-minute data for today
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        rates = mt5.copy_rates_range(
            symbol,
            mt5.TIMEFRAME_M5,
            today_start,
            now
        )
        
        if rates is None or len(rates) < 1:
            return structures
            
        # Calculate session ranges
        for session_name, (start_hour, end_hour) in sessions.items():
            session_candles = []
            
            for rate in rates:
                candle_time = datetime.fromtimestamp(rate['time'])
                if start_hour <= candle_time.hour < end_hour:
                    session_candles.append(rate)
                    
            if session_candles:
                session_high = max(c['high'] for c in session_candles)
                session_low = min(c['low'] for c in session_candles)
                
                structures.append(Structure(
                    level=session_high,
                    structure_type='resistance',
                    source='session_high',
                    strength=6,
                    description=f"{session_name.title()} Session High"
                ))
                
                structures.append(Structure(
                    level=session_low,
                    structure_type='support',
                    source='session_low',
                    strength=6,
                    description=f"{session_name.title()} Session Low"
                ))
                
        return structures
        
    def find_nearest_structure(
        self,
        structures: List[Structure],
        current_price: float,
        direction: str = 'both',
        min_distance_pips: float = 5.0
    ) -> Optional[Structure]:
        """
        Find nearest structure in given direction
        
        Args:
            structures: List of Structure objects
            current_price: Current market price
            direction: 'above', 'below', or 'both'
            min_distance_pips: Minimum distance in pips
        """
        min_distance = min_distance_pips * self.pip_value * 100
        
        candidates = []
        
        for s in structures:
            distance = s.level - current_price
            
            if direction == 'above' and distance > min_distance:
                candidates.append(s)
            elif direction == 'below' and distance < -min_distance:
                candidates.append(s)
            elif direction == 'both' and abs(distance) > min_distance:
                candidates.append(s)
                
        if not candidates:
            return None
            
        # Return closest
        return min(candidates, key=lambda s: abs(s.level - current_price))
        
    def structure_conflicts(
        self,
        entry_price: float,
        stop_loss: float,
        take_profit: float,
        structures: List[Structure]
    ) -> Dict:
        """
        Check for structure conflicts with proposed trade
        
        Returns dict with conflict analysis
        """
        conflicts = []
        
        for s in structures:
            # Check if structure is between entry and SL
            if min(entry_price, stop_loss) < s.level < max(entry_price, stop_loss):
                conflicts.append({
                    'level': s.level,
                    'type': 'sl_conflict',
                    'structure': s,
                    'severity': 'high' if s.strength >= 7 else 'medium'
                })
                
            # Check if structure is between entry and TP
            if min(entry_price, take_profit) < s.level < max(entry_price, take_profit):
                conflicts.append({
                    'level': s.level,
                    'type': 'tp_obstacle',
                    'structure': s,
                    'severity': 'high' if s.strength >= 7 else 'low'
                })
                
        return {
            'has_conflicts': len(conflicts) > 0,
            'conflicts': conflicts,
            'high_severity': any(c['severity'] == 'high' for c in conflicts)
        }

    def detect_swing_points(self, symbol: str, lookback: int = 7, timeframe=None) -> List[SwingPoint]:
        """
        Detect swing highs and swing lows from candle data.

        A swing high is the highest high in a ±lookback window.
        A swing low is the lowest low in a ±lookback window.

        Args:
            symbol: Trading symbol
            lookback: Number of candles on each side to confirm swing (default 7)
            timeframe: MT5 timeframe (default M5)

        Returns:
            List of SwingPoint objects sorted by time
        """
        if timeframe is None:
            timeframe = mt5.TIMEFRAME_M5

        # Get enough candles for detection
        from_time = datetime.now() - timedelta(hours=4)
        to_time = datetime.now()

        rates = mt5.copy_rates_range(symbol, timeframe, from_time, to_time)

        if rates is None or len(rates) < (lookback * 2 + 1):
            logger.warning(f"[SWING] Insufficient data for swing detection: {len(rates) if rates else 0} candles")
            return []

        swing_points = []

        for i in range(lookback, len(rates) - lookback):
            high = rates[i]['high']
            low = rates[i]['low']
            candle_time = datetime.fromtimestamp(rates[i]['time'])

            # Check for swing high
            is_swing_high = True
            for j in range(-lookback, lookback + 1):
                if j == 0:
                    continue
                if rates[i + j]['high'] >= high:
                    is_swing_high = False
                    break

            if is_swing_high:
                swing_points.append(SwingPoint(
                    index=i,
                    price=high,
                    time=candle_time,
                    swing_type='swing_high',
                    strength=min(10, lookback)
                ))

            # Check for swing low
            is_swing_low = True
            for j in range(-lookback, lookback + 1):
                if j == 0:
                    continue
                if rates[i + j]['low'] <= low:
                    is_swing_low = False
                    break

            if is_swing_low:
                swing_points.append(SwingPoint(
                    index=i,
                    price=low,
                    time=candle_time,
                    swing_type='swing_low',
                    strength=min(10, lookback)
                ))

        # Sort by time
        swing_points.sort(key=lambda sp: sp.time)

        logger.info(f"[SWING] Detected {len(swing_points)} swing points for {symbol}")
        return swing_points

    def detect_bos(self, symbol: str, current_price: float, lookback: int = 7) -> Optional[BOSSignal]:
        """
        Detect Break of Structure (BOS).

        Bullish BOS: Price breaks above the most recent swing high.
        Bearish BOS: Price breaks below the most recent swing low.

        Args:
            symbol: Trading symbol
            current_price: Current market price
            lookback: Swing point lookback (default 7)

        Returns:
            BOSSignal if BOS detected, None otherwise
        """
        swing_points = self.detect_swing_points(symbol, lookback)

        if len(swing_points) < 2:
            return None

        # Find the most recent swing high and swing low
        recent_highs = [sp for sp in swing_points if sp.swing_type == 'swing_high']
        recent_lows = [sp for sp in swing_points if sp.swing_type == 'swing_low']

        if not recent_highs or not recent_lows:
            return None

        last_swing_high = recent_highs[-1]
        last_swing_low = recent_lows[-1]

        # Check for bullish BOS (break above swing high)
        if current_price > last_swing_high.price:
            # Calculate strength based on breakout distance
            breakout_distance = current_price - last_swing_high.price
            range_size = last_swing_high.price - last_swing_low.price if last_swing_low.price < last_swing_high.price else 1

            strength_ratio = breakout_distance / range_size if range_size > 0 else 0
            strength = min(10, max(1, int(strength_ratio * 10) + 5))

            return BOSSignal(
                direction='BULLISH',
                strength=strength,
                breakout_level=last_swing_high.price,
                description=f"Bullish BOS: Price {current_price:.2f} broke above swing high {last_swing_high.price:.2f}"
            )

        # Check for bearish BOS (break below swing low)
        if current_price < last_swing_low.price:
            # Calculate strength based on breakout distance
            breakout_distance = last_swing_low.price - current_price
            range_size = last_swing_high.price - last_swing_low.price if last_swing_high.price > last_swing_low.price else 1

            strength_ratio = breakout_distance / range_size if range_size > 0 else 0
            strength = min(10, max(1, int(strength_ratio * 10) + 5))

            return BOSSignal(
                direction='BEARISH',
                strength=strength,
                breakout_level=last_swing_low.price,
                description=f"Bearish BOS: Price {current_price:.2f} broke below swing low {last_swing_low.price:.2f}"
            )

        return None

    def detect_choch(self, symbol: str, current_price: float, current_trend: str, lookback: int = 7) -> Optional[ChoChSignal]:
        """
        Detect Change of Character (ChoCh).

        ChoCh occurs when price breaks structure in the opposite direction of the current trend.
        - If trend is UP and price breaks below a swing low = Bearish ChoCh
        - If trend is DOWN and price breaks above a swing high = Bullish ChoCh

        Args:
            symbol: Trading symbol
            current_price: Current market price
            current_trend: Current trend direction ('UP', 'DOWN', 'NEUTRAL')
            lookback: Swing point lookback (default 7)

        Returns:
            ChoChSignal if ChoCh detected, None otherwise
        """
        if current_trend == 'NEUTRAL':
            return None

        swing_points = self.detect_swing_points(symbol, lookback)

        if len(swing_points) < 2:
            return None

        # Find the most recent swing high and swing low
        recent_highs = [sp for sp in swing_points if sp.swing_type == 'swing_high']
        recent_lows = [sp for sp in swing_points if sp.swing_type == 'swing_low']

        if not recent_highs or not recent_lows:
            return None

        last_swing_high = recent_highs[-1]
        last_swing_low = recent_lows[-1]

        # Bearish ChoCh: Uptrend but price breaks below swing low
        if current_trend == 'UP' and current_price < last_swing_low.price:
            confidence = min(90, 60 + int((last_swing_low.price - current_price) / (last_swing_high.price - last_swing_low.price) * 30) if last_swing_high.price > last_swing_low.price else 60)

            return ChoChSignal(
                direction='BEARISH',
                confidence=confidence,
                previous_trend='UP',
                description=f"Bearish ChoCh: Uptrend broken, price {current_price:.2f} below swing low {last_swing_low.price:.2f}"
            )

        # Bullish ChoCh: Downtrend but price breaks above swing high
        if current_trend == 'DOWN' and current_price > last_swing_high.price:
            confidence = min(90, 60 + int((current_price - last_swing_high.price) / (last_swing_high.price - last_swing_low.price) * 30) if last_swing_high.price > last_swing_low.price else 60)

            return ChoChSignal(
                direction='BULLISH',
                confidence=confidence,
                previous_trend='DOWN',
                description=f"Bullish ChoCh: Downtrend broken, price {current_price:.2f} above swing high {last_swing_high.price:.2f}"
            )

        return None
