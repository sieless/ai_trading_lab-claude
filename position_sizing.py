# ============================================
# SHARED POSITION SIZING - Live & Backtest Parity
# Single source of truth for lot size calculation
# ============================================

import math
import numpy as np
from typing import Dict, List, Optional
from config import (
    RISK_PER_TRADE_DYNAMIC, TARGET_BALANCE, ALLOWED_LOT_STEPS,
    quantize_lot_size, KELLY_MAX_FRACTION, KELLY_USE_FRACTIONAL,
    KELLY_FRACTIONAL_FACTOR, MAX_DRAWDOWN_PERCENT,
    DRAWDOWN_HALT_PERCENT, DRAWDOWN_REDUCE_PERCENT,
    CONSECUTIVE_LOSS_HALT, PIP_VALUE
)


# ============================================
# KELLY CRITERION SIZING
# ============================================
class KellySizer:
    def __init__(self, max_fraction: float = KELLY_MAX_FRACTION,
                 use_fractional: bool = KELLY_USE_FRACTIONAL,
                 fractional_factor: float = KELLY_FRACTIONAL_FACTOR):
        self.max_fraction = max_fraction
        self.use_fractional = use_fractional
        self.fractional_factor = fractional_factor

    def calculate(self, win_rate: float, avg_win: float, avg_loss: float) -> float:
        if avg_loss == 0 or win_rate >= 1:
            return self.max_fraction

        b = avg_win / abs(avg_loss) if avg_loss != 0 else 1
        p = win_rate
        q = 1 - p

        kelly = (p * b - q) / b
        kelly = max(0, min(kelly, self.max_fraction))

        if self.use_fractional:
            kelly *= self.fractional_factor

        return float(kelly)

    def from_trade_history(self, trade_history: List[Dict]) -> Dict:
        if not trade_history:
            return {"kelly_fraction": 0.1, "confidence": "low",
                    "reason": "No history - using conservative 10%"}

        wins = [t for t in trade_history if t.get("profit", 0) > 0]
        losses = [t for t in trade_history if t.get("profit", 0) <= 0]

        total = len(trade_history)
        win_rate = len(wins) / total if total > 0 else 0.5

        avg_win = np.mean([t.get("profit", 0) for t in wins]) if wins else 1
        avg_loss = abs(np.mean([t.get("profit", 0) for t in losses])) if losses else 1

        kelly = self.calculate(win_rate, avg_win, avg_loss)

        if kelly > 0.2:
            conf = "high"
        elif kelly > 0.1:
            conf = "medium"
        else:
            conf = "low"

        return {
            "kelly_fraction": round(kelly, 4),
            "win_rate": round(win_rate, 3),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "confidence": conf,
            "reason": f"Kelly={kelly:.2%} (WR={win_rate:.0%}, W/L={avg_win:.2f}/{avg_loss:.2f})"
        }


# ============================================
# VaR / CVaR CALCULATOR
# ============================================
class RiskMetrics:
    def __init__(self, confidence: float = 0.95, lookback_days: int = 30):
        self.confidence = confidence
        self.lookback_days = lookback_days

    def var_cvar(self, returns: List[float]) -> Dict:
        if len(returns) < 10:
            return {"var_95": 0.02, "cvar_95": 0.03, "volatility": 0, "status": "insufficient_data"}

        arr = np.array(returns)
        mu = np.mean(arr)
        sigma = np.std(arr, ddof=1)

        var = abs(np.percentile(arr, (1 - self.confidence) * 100))
        tail = arr[arr <= -var]
        cvar = abs(np.mean(tail)) if len(tail) > 0 else var

        annual_vol = sigma * np.sqrt(365)

        return {
            "var_95": round(float(var), 4),
            "cvar_95": round(float(cvar), 4),
            "volatility": round(float(annual_vol), 4),
            "mean_return": round(float(mu), 4),
            "samples": len(arr),
            "status": "ok"
        }

    def daily_risk_limit(self, balance: float, var_95: float) -> Dict:
        daily_var = balance * var_95
        return {
            "daily_var_amount": round(daily_var, 2),
            "max_daily_loss": round(balance * 0.02, 2),
            "max_position_risk": round(balance * 0.01, 2),
        }


# ============================================
# DRAWDOWN CIRCUIT BREAKER
# ============================================
class DrawdownCircuitBreaker:
    def __init__(self, halt_at: float = DRAWDOWN_HALT_PERCENT, reduce_at: float = DRAWDOWN_REDUCE_PERCENT):
        self.halt_at = halt_at
        self.reduce_at = reduce_at
        self.peak_balance = 0.0
        self.current_dd = 0.0

    def update(self, current_balance: float) -> Dict:
        if current_balance > self.peak_balance:
            self.peak_balance = current_balance

        self.current_dd = ((self.peak_balance - current_balance) / self.peak_balance * 100) if self.peak_balance > 0 else 0.0

        if self.current_dd >= self.halt_at:
            return {
                "action": "HALT_ALL_TRADING",
                "drawdown": round(self.current_dd, 2),
                "peak": round(self.peak_balance, 2),
                "reason": f"Drawdown {self.current_dd:.1f}% exceeded halt threshold {self.halt_at}%"
            }
        elif self.current_dd >= self.reduce_at:
            scale = max(0.1, 1 - (self.current_dd - self.reduce_at) / (self.halt_at - self.reduce_at))
            return {
                "action": "REDUCE_SIZE",
                "drawdown": round(self.current_dd, 2),
                "scale": round(scale, 2),
                "peak": round(self.peak_balance, 2),
                "reason": f"Drawdown {self.current_dd:.1f}% - reducing size to {scale:.0%}"
            }

        return {
            "action": "NORMAL",
            "drawdown": round(self.current_dd, 2),
            "scale": 1.0,
            "peak": round(self.peak_balance, 2),
            "reason": f"Drawdown {self.current_dd:.1f}% within normal range"
        }

    def set_peak(self, peak: float):
        self.peak_balance = peak


# ============================================
# REGIME ADAPTER
# ============================================
class RegimeAdapter:
    def __init__(self, lookback: int = 20):
        self.lookback = lookback

    def detect_regime(self, returns: List[float]) -> str:
        if len(returns) < self.lookback:
            return "unknown"

        recent = np.array(returns[-self.lookback:])
        vol = np.std(recent, ddof=1)
        mean_ret = np.mean(recent)

        long_vol = np.std(np.array(returns), ddof=1) if len(returns) > 50 else vol

        if vol > long_vol * 2:
            return "high_volatility"
        elif vol < long_vol * 0.5:
            return "low_volatility"
        elif mean_ret > 0:
            return "trending_up"
        elif mean_ret < 0:
            return "trending_down"
        else:
            return "ranging"

    def get_multiplier(self, regime: str) -> float:
        multipliers = {
            "high_volatility": 0.3,
            "low_volatility": 0.8,
            "trending_up": 1.2,
            "trending_down": 0.6,
            "ranging": 0.5,
            "unknown": 0.5,
        }
        return multipliers.get(regime, 0.5)


# ============================================
# DYNAMIC RISK SCALER
# Adjusts base risk based on: growth progress, drawdown, volatility regime
# ============================================
def calculate_dynamic_risk_pct(
    current_equity: float,
    starting_equity: float,
    peak_equity: float,
    baseline_vol: float,
    current_vol: float,
    base_risk_pct: float = 1.5,
    min_risk_pct: float = 0.5,
    max_risk_pct: float = 2.5,
    growth_boost_cap: float = 0.5,      # Max additional risk from growth (50% boost)
    dd_reduce_cap: float = 0.6,          # Max reduction from drawdown (60% reduction)
    vol_reduce_cap: float = 0.7          # Max reduction from high volatility (70% reduction)
) -> float:
    """
    Calculate dynamically adjusted risk percentage based on:
    1. Growth progress - increase risk as equity grows (compounding accelerator)
    2. Drawdown - reduce risk during drawdowns (capital preservation)
    3. Volatility regime - reduce risk in high vol environments
    
    Returns: Adjusted risk percentage (e.g., 1.5% -> 2.2% during growth, 0.8% during drawdown)
    """
    import math
    
    # --- 1. GROWTH-BASED SCALING ---
    # Linear scale from starting_equity to peak_equity
    # At starting_equity: multiplier = 1.0
    # At peak_equity: multiplier = 1.0 + growth_boost_cap
    if peak_equity > starting_equity:
        growth_progress = min(1.0, (current_equity - starting_equity) / (peak_equity - starting_equity))
        growth_multiplier = 1.0 + (growth_progress * growth_boost_cap)
    else:
        growth_multiplier = 1.0
    
    # --- 2. DRAWDOWN-BASED SCALING ---
    # Reduce risk as drawdown increases
    if peak_equity > 0:
        current_dd = (peak_equity - current_equity) / peak_equity
        # At 0% DD: multiplier = 1.0
        # At max_dd (20%): multiplier = 1.0 - dd_reduce_cap = 0.4
        dd_multiplier = max(1.0 - dd_reduce_cap, 1.0 - (current_dd / 0.2) * dd_reduce_cap)
    else:
        dd_multiplier = 1.0
    
    # --- 3. VOLATILITY REGIME SCALING ---
    # Reduce risk when current vol significantly exceeds baseline
    if baseline_vol > 0:
        vol_ratio = current_vol / baseline_vol
        # At vol_ratio = 1.0: multiplier = 1.0
        # At vol_ratio = 2.0: multiplier = 1.0 - vol_reduce_cap = 0.3
        vol_multiplier = max(1.0 - vol_reduce_cap, 1.0 - (vol_ratio - 1.0) * vol_reduce_cap)
    else:
        vol_multiplier = 1.0
    
    # --- COMBINE ALL MULTIPLIERS ---
    combined_multiplier = growth_multiplier * dd_multiplier * vol_multiplier
    
    # Apply to base risk
    adjusted_risk = base_risk_pct * combined_multiplier
    
    # Clamp to bounds
    return max(min_risk_pct, min(max_risk_pct, adjusted_risk))


# ============================================
# LOT SIZE QUANTIZER - FLOOR ONLY (never round up)
# ============================================
def quantize_lot_down(desired_lot: float, allowed_steps: List[float] = None) -> float:
    """
    Floor to nearest allowed lot step. NEVER round up - prevents overexposure.
    """
    if allowed_steps is None:
        allowed_steps = ALLOWED_LOT_STEPS
    
    if desired_lot < allowed_steps[0]:
        return allowed_steps[0]
    
    for i, step in enumerate(allowed_steps):
        if desired_lot < step:
            return allowed_steps[i - 1] if i > 0 else allowed_steps[0]
    
    return allowed_steps[-1]


def quantize_lot_size(desired_lot: float) -> float:
    """Backward compatible - uses floor quantization"""
    return quantize_lot_down(desired_lot)


# ============================================
# DERIV STOP LOSS IN STEPS
# ============================================
def calculate_deriv_sl_steps(
    current_vol_price: float,
    sl_multiplier: float = 2.0,
    tick_size: float = 0.01
) -> float:
    """Calculate stop loss in Deriv steps from volatility."""
    if current_vol_price <= 0:
        return 50.0
    volatility_per_minute = current_vol_price * math.sqrt(60)
    sl_price = sl_multiplier * volatility_per_minute
    sl_steps = sl_price / tick_size
    return max(10.0, sl_steps)


# ============================================
# DERIV LOT SIZE CALCULATION (Correct Formula)
# ============================================
def calculate_deriv_lot_size(
    balance: float,
    risk_pct: float,
    sl_steps: float,
    min_lot: float = 0.01,
    lot_quantum: float = 0.01
) -> float:
    """
    CORRECT DERIV FORMULA: lot_size = (balance * risk%) / sl_steps
    NO division by 10, NO tick_value - Deriv uses $1 per step per lot.
    """
    if sl_steps <= 0 or balance <= 0 or risk_pct <= 0:
        return min_lot

    raw_lot = (balance * (risk_pct / 100.0)) / sl_steps
    quantized_lot = math.floor(raw_lot / lot_quantum) * lot_quantum
    return max(min_lot, quantized_lot)


# ============================================
# DYNAMIC RISK SCALER (Growth/Drawdown/Volatility)
# ============================================
def calculate_dynamic_risk_pct(
    current_equity: float,
    peak_equity: float,
    volatility_ratio: float,  # current_vol / baseline_vol
    base_risk_pct: float,
    growth_scale_max: float = 1.5,      # Max multiplier during growth
    drawdown_scale_min: float = 0.4,    # Min multiplier during drawdown
    vol_scale_min: float = 0.5,         # Min multiplier during high vol
    vol_scale_max: float = 1.2,         # Max multiplier during low vol
) -> float:
    """
    Calculate dynamic risk percentage based on:
    1. Growth phase: Scale UP risk as equity grows toward target
    2. Drawdown: Scale DOWN risk during drawdown
    3. Volatility regime: Scale based on current vs baseline volatility
    
    Returns adjusted risk percentage.
    """
    import math
    
    # 1. GROWTH SCALING - increases risk as equity approaches target
    # Linear scaling from 1.0 at start to growth_scale_max at target
    if peak_equity > 0:
        growth_progress = min(1.0, current_equity / peak_equity)
    else:
        growth_progress = 0.0
    
    growth_multiplier = 1.0 + (growth_scale_max - 1.0) * growth_progress
    growth_multiplier = min(growth_scale_max, max(1.0, growth_multiplier))
    
    # 2. DRAWDOWN SCALING - reduces risk during drawdown
    if peak_equity > 0:
        drawdown_pct = (peak_equity - current_equity) / peak_equity
    else:
        drawdown_pct = 0.0
    
    # Linear scale: at 0% DD = 1.0, at 20% DD = drawdown_scale_min
    drawdown_multiplier = 1.0 - (1.0 - drawdown_scale_min) * min(1.0, drawdown_pct / 0.20)
    drawdown_multiplier = max(drawdown_scale_min, min(1.0, drawdown_multiplier))
    
    # 3. VOLATILITY REGIME SCALING
    # volatility_ratio = current_vol / baseline_vol
    # < 0.8 (low vol) -> scale up to vol_scale_max
    # > 1.5 (high vol) -> scale down to vol_scale_min
    if volatility_ratio <= 0.8:
        vol_multiplier = vol_scale_max
    elif volatility_ratio >= 1.5:
        vol_multiplier = vol_scale_min
    else:
        # Linear interpolation between 0.8 and 1.5
        t = (volatility_ratio - 0.8) / (1.5 - 0.8)
        vol_multiplier = vol_scale_max - t * (vol_scale_max - vol_scale_min)
    
    vol_multiplier = max(vol_scale_min, min(vol_scale_max, vol_multiplier))
    
    # Combined multiplier
    combined_multiplier = growth_multiplier * drawdown_multiplier * vol_multiplier
    
    # Apply to base risk
    adjusted_risk = base_risk_pct * combined_multiplier
    
    # Clamp to reasonable bounds
    return max(0.3, min(3.0, adjusted_risk_pct))


# ============================================
# COMPREHENSIVE POSITION SIZING (Live & Backtest)
# ============================================
def calculate_position_size(
    signal_strength: float,           # -1.0 to +1.0 (directional signal)
    signal_confidence: float,         # 0.0 to 1.0 (confidence in signal)
    current_vol_price: float,         # Price volatility (price units / sqrt(minute))
    latency_p99_ms: float,            # 99th percentile order latency (ms)
    equity: float,                    # Current account equity
    symbol_config: Dict,              # {tick_size, sl_multiplier, lot_quantum, min_lot, max_lot}
    kelly_result: Dict,               # From KellySizer.from_trade_history()
    dd_result: Dict,                  # From DrawdownCircuitBreaker.update()
    regime_mult: float,               # From RegimeAdapter.get_multiplier()
    session_data: Dict,               # Session config (lot_multiplier, etc.)
    trade_profits: List[float]        # Recent trade profits for Kelly calc
) -> float:
    """
    Comprehensive position sizing used by BOTH live and backtest.
    Returns: Lot size (positive for BUY, negative for SELL) ready for execution.
    """
    import math
    
    # Symbol config with defaults
    tick_size = symbol_config.get('tick_size', 0.01)
    sl_multiplier = symbol_config.get('sl_multiplier', 2.0)
    lot_quantum = symbol_config.get('lot_quantum', 0.01)
    min_lot = symbol_config.get('min_lot', 0.01)
    max_lot = symbol_config.get('max_lot', 0.1)

    # ===== STEP 1: DYNAMIC RISK SCALER =====
    # Get peak equity from state manager (or use passed equity as fallback)
    try:
        from state_manager import get_peak_equity
        peak_equity = get_peak_equity()
        if peak_equity <= 0:
            peak_equity = equity  # fallback
    except:
        peak_equity = equity
    
    # Calculate baseline volatility (could be stored in state or use a default)
    baseline_vol = 0.001  # default fallback
    
    # Use dynamic risk scaler
    base_risk_pct = calculate_dynamic_risk_pct(
        current_equity=equity,
        peak_equity=peak_equity,
        volatility_ratio=current_vol_price / baseline_vol if baseline_vol > 0 else 1.0,
        base_risk_pct=RISK_PER_TRADE_DYNAMIC,
        growth_scale_max=1.5,
        drawdown_scale_min=0.4,
        vol_scale_min=0.5,
        vol_scale_max=1.2,
    )
    
    # Apply signal confidence and Kelly edge factor
    kelly_frac = kelly_result.get('kelly_fraction', 0.1)
    edge_factor = max(0.0, kelly_frac)
    base_risk_pct = base_risk_pct * signal_confidence * (edge_factor / 0.25 + 0.5)
    base_risk_pct = min(MAX_RISK_PCT, max(MIN_RISK_PCT, base_risk_pct))

    # ===== STEP 2: VOLATILITY-BASED STOP LOSS (IN DERIV STEPS) =====
    sl_steps = calculate_deriv_sl_steps(
        current_vol_price=current_vol_price,
        sl_multiplier=sl_multiplier,
        tick_size=tick_size
    )

    # ===== STEP 3: LATENCY ADJUSTMENT (WIDEN SL FOR SLIPPAGE) =====
    volatility_per_ms = current_vol_price / math.sqrt(60 * 1000)
    expected_slippage_steps = latency_p99_ms * volatility_per_ms / tick_size
    effective_sl_steps = sl_steps * (1.0 + LATENCY_SL_MULTIPLIER * (expected_slippage_steps / sl_steps))
    effective_sl_steps = max(sl_steps, effective_sl_steps)

    # ===== STEP 4: REGIME ADJUSTMENT (already included in dynamic scaler) =====
    # Dynamic scaler already handles regime, drawdown, and growth
    # Apply only regime multiplier from RegimeAdapter
    regime_adj = max(0.3, regime_mult)

    # ===== STEP 5: FINAL RISK % =====
    final_risk_pct = base_risk_pct * regime_adj
    final_risk_pct = min(MAX_RISK_PCT, max(MIN_RISK_PCT, final_risk_pct))

    # ===== STEP 6: CALCULATE DERIV LOT SIZE =====
    lot_size = calculate_deriv_lot_size(
        balance=equity,
        risk_pct=final_risk_pct,
        sl_steps=effective_sl_steps,
        min_lot=min_lot,
        lot_quantum=lot_quantum
    )

    return math.copysign(lot_size, signal_strength)


# ============================================
# BACKTEST-COMPATIBLE INTERFACE
# ============================================
class BacktestPositionSizer:
    """
    Wrapper for backtest engine that mimics live RiskAgent interface.
    Uses the same calculate_position_size() function for parity.
    """
    
    def __init__(self, initial_balance: float = 10000.0):
        self.initial_balance = initial_balance
        self.current_balance = initial_balance
        self.peak_balance = initial_balance
        self.kelly_sizer = KellySizer()
        self.risk_metrics = RiskMetrics()
        self.dd_circuit = DrawdownCircuitBreaker()
        self.regime_adapter = RegimeAdapter()
        self.trade_history = []
        self.trade_profits = []
        
    def update_balance(self, new_balance: float):
        self.current_balance = new_balance
        if new_balance > self.peak_balance:
            self.peak_balance = new_balance
        self.dd_circuit.update(new_balance)
    
    def record_trade(self, profit: float):
        self.trade_profits.append(profit)
        self.trade_history.append({"profit": profit})
        if len(self.trade_profits) > 100:
            self.trade_profits = self.trade_profits[-100:]
        if len(self.trade_history) > 100:
            self.trade_history = self.trade_history[-100:]
    
    def get_position_size(self, signal: Dict, symbol: str, current_vol: float, latency_ms: float) -> float:
        """Calculate lot size for a backtest signal."""
        
        # Symbol config
        is_synthetic = "Index" in symbol or "Volatility" in symbol or "Boom" in symbol or "Crash" in symbol
        tick_size = 0.01 if is_synthetic else 0.0001
        sl_multiplier = 2.0 if is_synthetic else 1.5
        lot_quantum = 0.01
        min_lot = 0.01
        max_lot = 0.1  # Max 0.1 lot on $10k account
        
        symbol_config = {
            'tick_size': tick_size,
            'sl_multiplier': sl_multiplier,
            'lot_quantum': lot_quantum,
            'min_lot': min_lot,
            'max_lot': max_lot
        }
        
        # Kelly
        kelly_result = self.kelly_sizer.from_trade_history(self.trade_history)
        
        # Drawdown
        dd_result = self.dd_circuit.update(self.current_balance)
        
        # Regime
        regime = self.regime_adapter.detect_regime(self.trade_profits)
        regime_mult = self.regime_adapter.get_multiplier(regime)
        
        # Session (simplified for backtest)
        session_data = {"lot_multiplier": 1.0}
        
        # Signal direction & confidence
        signal_strength = 1.0 if signal.get("signal") == "BUY" else -1.0
        signal_confidence = signal.get("confidence", 75) / 100.0
        
        lot = calculate_position_size(
            signal_strength=signal_strength,
            signal_confidence=signal_confidence,
            current_vol_price=current_vol,
            latency_p99_ms=latency_ms,
            equity=self.current_balance,
            symbol_config=symbol_config,
            kelly_result=kelly_result,
            dd_result=dd_result,
            regime_mult=regime_mult,
            session_data=session_data,
            trade_profits=self.trade_profits
        )
        
        return lot


# ============================================
# EXPORTS
# ============================================
__all__ = [
    'KellySizer',
    'RiskMetrics', 
    'DrawdownCircuitBreaker',
    'RegimeAdapter',
    'quantize_lot_down',
    'quantize_lot_size',
    'calculate_deriv_sl_steps',
    'calculate_deriv_lot_size',
    'calculate_position_size',
    'BacktestPositionSizer',
]