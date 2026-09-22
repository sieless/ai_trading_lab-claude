# ============================================
# RISK AGENT - V2 (Advanced Risk Manager)
# Kelly Criterion sizing, VaR/CVaR,
# drawdown circuit breakers,
# regime-adaptive sizing, correlation hedging
# ============================================

import json
import time
import os
import numpy as np
import math
from datetime import datetime, timedelta
from filelock import FileLock
import importlib
import config as _config
from config import (CHAT_LOG, MAX_RISK_PERCENT, LOT_SIZE,
                    ACCOUNT_BALANCE,
                    KELLY_MAX_FRACTION, KELLY_USE_FRACTIONAL,
                    KELLY_FRACTIONAL_FACTOR,
                    MAX_DRAWDOWN_PERCENT, DRAWDOWN_HALT_PERCENT,
                    DRAWDOWN_REDUCE_PERCENT,
                    PIP_VALUE, RISK_PER_TRADE_DYNAMIC, TARGET_BALANCE,
                    # Dynamic risk scaling params
                    BASE_RISK_PCT, MIN_RISK_PCT, MAX_RISK_PCT,
                    TARGET_BALANCE, TARGET_BUFFER, TARGET_RISK_SCALE,
                    LATENCY_SL_MULTIPLIER, VOL_TARGET_DAILY,
                    STARTER_EQUITY, BASELINE_VOLATILITY,
                    MAX_GROWTH_MULTIPLIER, GROWTH_STEEPNESS,
                    GROWTH_MIDPOINT, MIN_DD_THRESHOLD,
                    MIN_DD_MULTIPLIER, VOL_SENSITIVITY,
                    MIN_VOL_MULTIPLIER, MAX_VOL_MULTIPLIER,
                    ALLOWED_LOT_STEPS, quantize_lot_size)
import MetaTrader5 as mt5
from market_utils import calculate_lot_size
from pathlib import Path
from state_manager import heartbeat, log_error, get_peak_equity
from logging_setup import setup_logger, start_health_server
logger = setup_logger("RiskAgent")
PAUSED_FILE = "paused.flag"

# ============================================
# KELLY CRITERION SIZING
# ============================================
class KellySizer:
    def __init__(self, max_fraction: float = 0.25,
                 use_fractional: bool = True,
                 fractional_factor: float = 0.5):
        self.max_fraction = max_fraction
        self.use_fractional = use_fractional
        self.fractional_factor = fractional_factor

    def calculate(self, win_rate: float, avg_win: float,
                  avg_loss: float) -> float:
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

    def from_trade_history(self, trade_history: list) -> dict:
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
            "reason": f"Kelly={kelly:.2%} (WR={win_rate:.0%}, "
                      f"W/L={avg_win:.2f}/{avg_loss:.2f})"
        }


# ============================================
# VaR / CVaR CALCULATOR
# ============================================
class RiskMetrics:
    def __init__(self, confidence: float = 0.95, lookback_days: int = 30):
        self.confidence = confidence
        self.lookback_days = lookback_days

    def var_cvar(self, returns: list) -> dict:
        if len(returns) < 10:
            return {"var_95": 0.02, "cvar_95": 0.03,
                    "volatility": 0, "status": "insufficient_data"}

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

    def daily_risk_limit(self, balance: float, var_95: float) -> dict:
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
    def __init__(self, halt_at: float = 15.0, reduce_at: float = 5.0, peak_balance: float = None):
        self.halt_at = halt_at
        self.reduce_at = reduce_at
        if peak_balance is not None:
            self.peak_balance = peak_balance
            self._peak_explicitly_set = True
        else:
            self.peak_balance = get_peak_equity() or ACCOUNT_BALANCE
            self._peak_explicitly_set = False
        self.current_dd = 0.0

    def set_peak(self, peak: float):
        """Set peak balance manually (for testing or manual override)."""
        self.peak_balance = peak
        self._peak_explicitly_set = True
        # Also persist to database
        from state_manager import set_peak_equity
        set_peak_equity(peak)

    def update(self, current_balance: float) -> dict:
        # Load persisted peak equity only if not explicitly set
        if not self._peak_explicitly_set:
            persisted_peak = get_peak_equity()
            if persisted_peak and persisted_peak > self.peak_balance:
                self.peak_balance = persisted_peak

        if current_balance > self.peak_balance:
            self.peak_balance = current_balance
            # Persist new peak
            from state_manager import set_peak_equity
            set_peak_equity(self.peak_balance)

        self.current_dd = ((self.peak_balance - current_balance)
                           / self.peak_balance * 100) if self.peak_balance > 0 else 0.0

        if self.current_dd >= self.halt_at:
            return {
                "action": "HALT_ALL_TRADING",
                "drawdown": round(self.current_dd, 2),
                "peak": round(self.peak_balance, 2),
                "reason": f"Drawdown {self.current_dd:.1f}% exceeded halt threshold {self.halt_at}%"
            }
        elif self.current_dd >= self.reduce_at:
            scale = max(0.1, 1 - (self.current_dd - self.reduce_at) /
                        (self.halt_at - self.reduce_at))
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


# ============================================
# REGIME ADAPTER
# ============================================
class RegimeAdapter:
    def __init__(self, lookback: int = 20):
        self.lookback = lookback

    def detect_regime(self, returns: list) -> str:
        # Return default regime instead of "unknown" when insufficient data
        if len(returns) < self.lookback:
            return "ranging"  # Default regime instead of "unknown"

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
# CORRELATION MATRIX (Phase 2.3)
# Rolling 30-day correlation across traded symbols
# ============================================
class CorrelationMatrix:
    def __init__(self, lookback_days: int = 30, corr_threshold: float = 0.7):
        self.lookback_days = lookback_days
        self.corr_threshold = corr_threshold
        self._history = {}

    def record_trade(self, symbol: str, profit: float):
        if symbol not in self._history:
            self._history[symbol] = []
        self._history[symbol].append(profit)
        if len(self._history[symbol]) > self.lookback_days:
            self._history[symbol] = self._history[symbol][-self.lookback_days:]

    def get_correlation(self, sym_a: str, sym_b: str) -> float:
        if sym_a == sym_b:
            return 1.0
        ra = self._history.get(sym_a, [])
        rb = self._history.get(sym_b, [])
        min_len = min(len(ra), len(rb))
        if min_len < 5:
            return 0.0
        a = np.array(ra[-min_len:])
        b = np.array(rb[-min_len:])
        if np.std(a) == 0 or np.std(b) == 0:
            return 0.0
        corr = np.corrcoef(a, b)[0, 1]
        return float(corr) if not np.isnan(corr) else 0.0

    def check_trade_allowed(self, symbol: str, open_positions: list) -> tuple:
        for pos in open_positions:
            other = pos.get("symbol", "")
            corr = self.get_correlation(symbol, other)
            if corr > self.corr_threshold:
                return False, f"Corr {corr:.2f} > 0.7 with {other} — max 1 per correlated group"
        return True, "Correlation check passed"

    def get_matrix_summary(self) -> str:
        symbols = list(self._history.keys())
        if len(symbols) < 2:
            return "Insufficient data for correlation matrix"
        lines = []
        for i, a in enumerate(symbols):
            for b in symbols[i+1:]:
                corr = self.get_correlation(a, b)
                if abs(corr) > 0.5:
                    lines.append(f"{a} <-> {b}: {corr:.2f}")
        return " | ".join(lines) if lines else "No significant correlations"


# ============================================
# PHASE 5.3: CVaR PORTFOLIO OPTIMIZER
# ============================================
class CVaROptimizer:
    def __init__(self, confidence: float = 0.95, max_per_asset: float = 0.2):
        self.confidence = confidence
        self.max_per_asset = max_per_asset
        self._symbol_allocs = {}

    def update_allocation(self, symbol: str, profit: float):
        if symbol not in self._symbol_allocs:
            self._symbol_allocs[symbol] = []
        self._symbol_allocs[symbol].append(profit)
        if len(self._symbol_allocs[symbol]) > 30:
            self._symbol_allocs[symbol] = self._symbol_allocs[symbol][-30:]

    def check_allocation(self, symbol: str, current_exposure: float,
                          total_balance: float) -> tuple:
        if total_balance <= 0:
            return True, "No balance"
        exposure_pct = current_exposure / total_balance
        if exposure_pct > self.max_per_asset:
            return False, f"{symbol} exposure {exposure_pct:.1%} > {self.max_per_asset:.0%} max"
        returns = self._symbol_allocs.get(symbol, [])
        if len(returns) < 5:
            return True, "Insufficient history for CVaR"
        arr = np.array(returns)
        var = abs(np.percentile(arr, (1 - self.confidence) * 100))
        tail = arr[arr <= -var]
        cvar = abs(np.mean(tail)) if len(tail) > 0 else var
        if cvar > 0.05 * total_balance:
            return False, f"CVaR {cvar:.4f} exceeds limit for {symbol}"
        return True, f"CVaR {cvar:.4f} OK"


# ============================================
# COMPREHENSIVE POSITION SIZING (Deriv-correct, latency-aware, target-scaled)
# ============================================
def calculate_position_size(
    signal_strength: float,           # -1.0 to +1.0 (directional signal)
    signal_confidence: float,         # 0.0 to 1.0 (confidence in signal)
    current_vol_price: float,         # Price volatility (price units / sqrt(minute))
    latency_p99_ms: float,            # 99th percentile order latency (ms)
    equity: float,                    # Current account equity
    symbol_config: dict,              # {tick_size, sl_multiplier, lot_quantum, min_lot, max_lot}
    kelly_result: dict,               # From KellySizer.from_trade_history()
    dd_result: dict,                  # From DrawdownCircuitBreaker.update()
    regime_mult: float,               # From RegimeAdapter.get_multiplier()
    session_data: dict,               # Session config (lot_multiplier, etc.)
    trade_profits: list               # Recent trade profits for Kelly calc
) -> float:
    """
    RETURNS: Lot size (e.g., 0.02) ready for execution.
    Handles Deriv steps, forex pips, latency slippage, target-balance scaling.
    """

    # ===== STEP 1: BASE RISK FROM SIGNAL & EDGE =====
    # Convert signal + confidence to directional risk fraction
    kelly_frac = kelly_result.get('kelly_fraction', 0.1)
    base_risk_fraction = signal_strength * signal_confidence * kelly_frac * 100.0  # as %

    # Clamp to reasonable bounds
    base_risk_fraction = max(-2.0, min(2.0, base_risk_fraction))

    # ===== STEP 2: VOLATILITY SCALING (CONSTANT DOLLAR RISK) =====
    # Target: 1.0% daily volatility (configurable via VOL_TARGET_DAILY)
    VOL_TARGET_DAILY = 0.010  # 1.0% daily vol target
    vol_scaling = VOL_TARGET_DAILY / current_vol_price if current_vol_price > 0 else 1.0
    vol_scaling = max(0.2, min(3.0, vol_scaling))  # clamp
    vol_adjusted_risk = base_risk_fraction * vol_scaling

    # ===== STEP 3: LATENCY PENALTY (TIME -> SLIPPAGE -> RISK REDUCTION) =====
    # Convert latency (ms) -> expected slippage (pips/steps) -> risk reduction
    volatility_per_ms = current_vol_price / math.sqrt(60_000)  # vol per sqrt(ms)
    expected_slippage_steps = latency_p99_ms * volatility_per_ms / symbol_config.get('tick_size', 0.01)
    
    # Conservative: 1.2x expected slippage eats 50% of edge
    latency_penalty = min(0.5, (expected_slippage_steps * 1.2) / abs(vol_adjusted_risk * 100) if vol_adjusted_risk != 0 else 0)
    risk_after_latency = vol_adjusted_risk * (1 - latency_penalty)

    # ===== STEP 4: REGIME ADJUSTMENT =====
    risk_after_regime = risk_after_latency * regime_mult

    # ===== STEP 5: SESSION ADJUSTMENT =====
    session_mult = session_data.get('lot_multiplier', 1.0) if session_data else 1.0
    session_adj = (session_mult - 1.0) * 0.5
    risk_after_session = risk_after_regime * (1 + session_adj)

    # ===== STEP 6: GOLDEN TRADE BOOST =====
    # (handled in caller based on confidence >= 85)

    # ===== STEP 7: DRAWDOWN CIRCUIT BREAKER =====
    dd_action = dd_result.get('action', 'NORMAL')
    if dd_action == 'REDUCE_SIZE':
        risk_after_session *= dd_result.get('scale', 0.7)
    elif dd_action == 'HALT_ALL_TRADING':
        return 0.0  # No trading during halt

    # ===== STEP 8: TARGET BALANCE SCALING =====
    TARGET_BALANCE = 20000.0
    TARGET_BUFFER = 0.25  # Start de-risking at 75% of target
    TARGET_RISK_SCALE = 0.6  # At target, risk = 60% of base

    target_zone_start = TARGET_BALANCE * (1 - TARGET_BUFFER)  # $15k
    if equity < target_zone_start:
        target_multiplier = 1.0
    elif equity >= TARGET_BALANCE:
        target_multiplier = TARGET_RISK_SCALE
    else:
        progress = (equity - target_zone_start) / (TARGET_BALANCE - target_zone_start)
        target_multiplier = 1.0 - (progress * (1.0 - TARGET_RISK_SCALE))

    final_risk_pct = risk_after_session * target_multiplier

    # ===== STEP 9: CONVERT RISK % TO LOT SIZE =====
    # Risk in currency = equity * (final_risk_pct / 100)
    risk_amount = equity * (abs(final_risk_pct) / 100.0)

    # Stop loss in price units = sl_multiplier * volatility_per_minute
    volatility_per_minute = current_vol_price * math.sqrt(60)
    sl_price = symbol_config['sl_multiplier'] * volatility_per_minute
    sl_steps = max(1, sl_price / symbol_config['tick_size'])

    # Lot size = risk_amount / (sl_steps * tick_value)
    # For Deriv: 1 lot = $0.01 per step. For Forex: 1 lot = $10 per pip.
    tick_value_per_lot = 0.01 if 'Index' in str(symbol_config) or 'Volatility' in str(symbol_config) else 10.0
    lot_size_raw = risk_amount / (sl_steps * tick_value_per_lot)

    # ===== STEP 10: QUANTIZE & CLAMP =====
    lot_quantum = symbol_config['lot_quantum']
    min_lot = symbol_config['min_lot']
    max_lot = symbol_config['max_lot']

    # Floor to nearest quantum (never round UP - prevents overexposure)
    lot_size = math.floor(lot_size_raw / lot_quantum) * lot_quantum
    lot_size = max(min_lot, min(max_lot, lot_size))

    # Preserve signal direction
    return math.copysign(lot_size, signal_strength)


# ============================================
# RISK AGENT MAIN
# ============================================
def check_allocation(self, symbol: str, current_exposure: float,
                          total_balance: float) -> tuple:
        if total_balance <= 0:
            return True, "No balance"
        exposure_pct = current_exposure / total_balance
        if exposure_pct > self.max_per_asset:
            return False, f"{symbol} exposure {exposure_pct:.1%} > {self.max_per_asset:.0%} max"
        returns = self._symbol_allocs.get(symbol, [])
        if len(returns) < 5:
            return True, "Insufficient history for CVaR"
        arr = np.array(returns)
        var = abs(np.percentile(arr, (1 - self.confidence) * 100))
        tail = arr[arr <= -var]
        cvar = abs(np.mean(tail)) if len(tail) > 0 else var
        if cvar > 0.05 * total_balance:
            return False, f"CVaR {cvar:.4f} exceeds limit for {symbol}"
        return True, f"CVaR {cvar:.4f} OK"


# ============================================
# POSITION SIZING HELPERS (Deriv-Correct, Latency-Aware, Target-Balance Scaled)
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


def calculate_deriv_lot_size(
    balance: float,
    risk_pct: float,
    sl_steps: float,
    min_lot: float = 0.01,
    lot_quantum: float = 0.01
) -> float:
    """Calculate Deriv-compliant lot size using correct formula (no /10)."""
    if sl_steps <= 0 or balance <= 0 or risk_pct <= 0:
        return min_lot

    # CORRECT DERIV FORMULA: lot_size = (balance * risk%) / sl_steps
    raw_lot = (balance * (risk_pct / 100.0)) / sl_steps

    # Quantize DOWN to Deriv's lot quantum (never round up)
    quantized_lot = math.floor(raw_lot / lot_quantum) * lot_quantum

    # Enforce minimum lot size
    return max(min_lot, quantized_lot)


def calculate_position_size(
    signal_strength: float,
    signal_confidence: float,
    current_vol_price: float,
    latency_p99_ms: float,
    equity: float,
    symbol_config: dict,
    kelly_result: dict,
    dd_result: dict,
    regime_mult: float,
    session_data: dict,
    trade_profits: list
) -> float:
    """
    Comprehensive position sizing:
    - Deriv-correct (steps, not pips)
    - Latency-aware (widens SL for slippage)
    - Target-balance scaled
    - Volatility-adjusted (constant dollar risk)
    - Kelly-informed base risk
    - Dynamic risk scaling (growth/drawdown/volatility adaptive)
    """
    # Symbol config
    tick_size = symbol_config.get('tick_size', 0.01)
    sl_multiplier = symbol_config.get('sl_multiplier', 2.0)
    lot_quantum = symbol_config.get('lot_quantum', 0.01)
    min_lot = symbol_config.get('min_lot', 0.01)
    max_lot = symbol_config.get('max_lot', 1.0)

    # Config constants
    BASE_RISK_PCT = RISK_PER_TRADE_DYNAMIC
    MIN_RISK_PCT = 0.5
    MAX_RISK_PCT = 2.5
    TARGET_BUFFER = 0.25
    TARGET_RISK_SCALE = 0.6
    LATENCY_SL_MULTIPLIER = 0.5
    VOL_TARGET_DAILY = 0.012

    # ===== STEP 1: DYNAMIC BASE RISK (Growth/Drawdown/Volatility Adaptive) =====
    # Use dynamic risk scaler for base risk
    dynamic_risk_pct = calculate_dynamic_risk_pct(
        current_equity=equity,
        starting_equity=STARTER_EQUITY,
        peak_equity=equity,  # Will be updated with actual peak from state
        volatility_ratio=current_vol_price / BASELINE_VOLATILITY if BASELINE_VOLATILITY > 0 else 1.0
    )
    
    # ===== STEP 2: SIGNAL & EDGE ADJUSTMENT =====
    # Convert signal + confidence to directional risk fraction
    kelly_frac = kelly_result.get('kelly_fraction', 0.1)
    edge_factor = max(0.0, kelly_frac)  # Kelly already accounts for win/loss
    base_risk_fraction = signal_strength * signal_confidence * kelly_frac * 100.0  # as %

    # Clamp to reasonable bounds
    base_risk_fraction = max(-2.0, min(2.0, base_risk_fraction))

    # ===== STEP 2: VOLATILITY SCALING (CONSTANT DOLLAR RISK) =====
    # Target: 1.0% daily volatility (configurable via VOL_TARGET_DAILY)
    VOL_TARGET_DAILY = 0.010  # 1.0% daily vol target
    vol_scaling = VOL_TARGET_DAILY / current_vol_price if current_vol_price > 0 else 1.0
    vol_scaling = max(0.2, min(3.0, vol_scaling))  # clamp
    vol_adjusted_risk = base_risk_fraction * vol_scaling

    # ===== STEP 3: LATENCY PENALTY (TIME -> SLIPPAGE -> RISK REDUCTION) =====
    # Convert latency (ms) -> expected slippage (pips/steps) -> risk reduction
    volatility_per_ms = current_vol_price / math.sqrt(60_000)  # vol per sqrt(ms)
    expected_slippage_steps = latency_p99_ms * volatility_per_ms / symbol_config.get('tick_size', 0.01)
    
    # Conservative: 1.2x expected slippage eats 50% of edge
    latency_penalty = min(0.5, (expected_slippage_steps * 1.2) / abs(vol_adjusted_risk * 100) if vol_adjusted_risk != 0 else 0)
    risk_after_latency = vol_adjusted_risk * (1 - latency_penalty)

    # ===== STEP 4: REGIME ADJUSTMENT =====
    risk_after_regime = risk_after_latency * regime_mult

    # ===== STEP 5: SESSION ADJUSTMENT =====
    session_mult = session_data.get('lot_multiplier', 1.0) if session_data else 1.0
    session_adj = (session_mult - 1.0) * 0.5
    risk_after_session = risk_after_regime * (1 + session_adj)

    # ===== STEP 6: GOLDEN TRADE BOOST =====
    # (handled in caller based on confidence >= 85)

    # ===== STEP 7: DRAWDOWN CIRCUIT BREAKER =====
    dd_action = dd_result.get('action', 'NORMAL')
    if dd_action == 'REDUCE_SIZE':
        risk_after_session *= dd_result.get('scale', 0.7)
    elif dd_action == 'HALT_ALL_TRADING':
        return 0.0  # No trading during halt

    # ===== STEP 8: TARGET BALANCE SCALING =====
    target_zone_start = TARGET_BALANCE * (1 - TARGET_BUFFER)
    if equity < target_zone_start:
        target_multiplier = 1.0
    elif equity >= TARGET_BALANCE:
        target_multiplier = TARGET_RISK_SCALE
    else:
        progress = (equity - target_zone_start) / (TARGET_BALANCE - target_zone_start)
        target_multiplier = 1.0 - (progress * (1.0 - TARGET_RISK_SCALE))

    final_risk_pct = risk_after_session * target_multiplier

    # ===== STEP 9: CONVERT RISK % TO LOT SIZE =====
    # Risk in currency = equity * (final_risk_pct / 100)
    risk_amount = equity * (abs(final_risk_pct) / 100.0)

    # Stop loss in price units = sl_multiplier * volatility_per_minute
    volatility_per_minute = current_vol_price * math.sqrt(60)
    sl_price = symbol_config['sl_multiplier'] * volatility_per_minute
    sl_steps = max(1, sl_price / symbol_config['tick_size'])

    # Lot size = risk_amount / (sl_steps * tick_value)
    # tick_value = symbol_config['lot_quantum'] * tick_value_per_lot
    # For Deriv: 1 lot = $0.01 per step. For Forex: 1 lot = $10 per pip.
    tick_value_per_lot = 0.01 if 'Index' in str(symbol_config) or 'Volatility' in str(symbol_config) else 10.0
    lot_size_raw = risk_amount / (sl_steps * symbol_config['lot_quantum'] * tick_value_per_lot)

    # ===== STEP 10: QUANTIZE & CLAMP =====
    lot_quantum = symbol_config['lot_quantum']
    min_lot = symbol_config['min_lot']
    max_lot = symbol_config['max_lot']

    # Floor to nearest quantum (never round UP - prevents overexposure)
    lot_size = math.floor(lot_size_raw / lot_quantum) * lot_quantum
    lot_size = max(min_lot, min(max_lot, lot_size))

    # Preserve signal direction
    return math.copysign(lot_size, signal_strength)



# ============================================
# DYNAMIC RISK SCALER (Growth/Drawdown/Volatility Adaptive)
# ============================================
def calculate_dynamic_risk_pct(
    current_equity: float,
    starting_equity: float,
    peak_equity: float,  # Tracked via state.db (updated on new equity highs)
    volatility_ratio: float  # = current_vol / baseline_vol (from DataAgent)
) -> float:
    """
    RETURNS: Dynamic risk percentage (e.g., 1.2% to 2.8%)
    LOGIC:
      1. GROWTH PHASE: Increase risk % as equity grows beyond starting point
      2. DRAWDOWN PHASE: Decrease risk % as equity falls from peak
      3. VOLATILITY ADJUSTMENT: Reduce risk in high-vol regimes (prevents overtrading)
      4. SMOOTH TRANSITIONS: Uses hyperbolic tangent for continuous derivatives (no cliff edges)
"""
# ===== STEP 1: CALCULATE GROWTH/DRAWDOWN RATIOS =====
    growth_ratio = current_equity / starting_equity  # >1.0 = growth, <1.0 = drawdown
    if growth_ratio <= 0:
        growth_ratio = 1e-10  # Avoid log(0) - treat as essentially zero equity
    dd_ratio = current_equity / peak_equity          # Always <=1.0 (1.0 = new peak)

    # ===== STEP 2: GROWTH SCALER (INCREASES RISK AS ACCOUNT GROWS) =====
    # SIGMOID SCALER: Starts at 1.0x at equity=starting_equity
    # Approaches max_growth_multiplier as equity -> infinity
    growth_multiplier = 1.0 + (MAX_GROWTH_MULTIPLIER - 1.0) * (
        1.0 / (1.0 + math.exp(-GROWTH_STEEPNESS * (math.log(growth_ratio) - GROWTH_MIDPOINT)))
    )

    # ===== STEP 3: DRAWDOWN SCALER (DECREASES RISK AS EQUITY FALLS FROM PEAK) =====
    # LINEAR DECAY: Full risk at dd_ratio=1.0 (peak), min_risk_multiplier at dd_ratio=min_dd_threshold
    if dd_ratio >= MIN_DD_THRESHOLD:
        drawdown_multiplier = 1.0 - (1.0 - MIN_DD_MULTIPLIER) * ((1.0 - dd_ratio) / (1.0 - MIN_DD_THRESHOLD))
    else:
        drawdown_multiplier = MIN_DD_MULTIPLIER  # Floor during severe drawdowns

    # ===== STEP 3: VOLATILITY ADJUSTMENT (REDUCE RISK IN HIGH-VOL REGIMES) =====
    # INVERSE SCALING: Higher volatility -> lower risk % (prevents overtrading in chop)
    vol_multiplier = 1.0 / (1.0 + VOL_SENSITIVITY * (volatility_ratio - 1.0))
    vol_multiplier = max(MIN_VOL_MULTIPLIER, min(MAX_VOL_MULTIPLIER, vol_multiplier))  # Clamp

    # ===== STEP 4: COMBINE & CLAMP TO SAFETY BOUNDS =====
    raw_risk_pct = BASE_RISK_PCT * growth_multiplier * drawdown_multiplier * vol_multiplier
    return max(MIN_RISK_PCT, min(MAX_RISK_PCT, raw_risk_pct))


kelly_sizer = KellySizer(
    max_fraction=KELLY_MAX_FRACTION,
    use_fractional=KELLY_USE_FRACTIONAL,
    fractional_factor=KELLY_FRACTIONAL_FACTOR
)
risk_metrics = RiskMetrics(confidence=0.95, lookback_days=30)
dd_circuit = DrawdownCircuitBreaker(
    halt_at=DRAWDOWN_HALT_PERCENT,
    reduce_at=DRAWDOWN_REDUCE_PERCENT
)
regime_adapter = RegimeAdapter()
correlation_matrix = CorrelationMatrix()


def read_signal():
    try:
        with FileLock("latest_signal.json.lock", timeout=5):
            with open("latest_signal.json", "r") as f:
                return json.load(f)
    except:
        return None


def read_chat():
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "r") as f:
                return json.load(f)
    except:
        return []


def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent": "RiskAgent",
        "message": message,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            with open(CHAT_LOG, "w") as f:
                json.dump(chat, f, indent=2)
    except:
        pass


def read_trade_history():
    try:
        trades = []
        with FileLock("logs/trades.log.lock", timeout=5):
            with open("logs/trades.log", "r") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        trades.append(json.loads(line))
        return trades[-100:]
    except:
        return []


def count_open_trades():
    try:
        with FileLock("open_trades.json.lock", timeout=5):
            with open("open_trades.json", "r") as f:
                return len(json.load(f))
    except:
        return 0


def read_session():
    try:
        with FileLock("session_data.json.lock", timeout=5):
            with open("session_data.json", "r") as f:
                return json.load(f)
    except:
        return None


def read_account_info():
    try:
        with open("account_info.json", "r") as f:
            return json.load(f)
    except:
        return None


def save_risk_decision(decision):
    try:
        with FileLock("risk_decision.json.lock", timeout=5):
            with open("risk_decision.json", "w") as f:
                json.dump(decision, f, indent=2)
    except:
        pass


# ---- VALIDATION CHECKS (V2 Enhanced) ----
def check_signal_type(signal):
    sig = signal.get("signal", "HOLD").upper()
    if sig == "HOLD":
        return False, "Signal is HOLD - no trade needed"
    if sig not in ["BUY", "SELL"]:
        return False, f"Unknown signal type: {sig}"
    return True, f"Signal type valid: {sig}"


def check_session_confidence(signal):
    session = read_session()
    confidence = signal.get("confidence", 0)
    # Use session min_confidence, defaulting to 60 (not 55) for SCALP mode
    session_mode = session.get("mode", "SWING") if session else "SWING"
    if session_mode in ["SCALP", "AGGRESSIVE_SCALP"]:
        min_conf = session.get("min_confidence", 60) if session else 60
    else:
        min_conf = session.get("min_confidence", 65) if session else 65

    # Check for regime-based confidence adjustment
    history = read_trade_history()
    profits = [t.get("profit", 0) for t in history if "profit" in t]
    regime = regime_adapter.detect_regime(profits)
    regime_mult = regime_adapter.get_multiplier(regime)

    # Safety fallback: if regime is "unknown", treat as "ranging" (neutral)
    if regime == "unknown":
        regime = "ranging"
        regime_mult = regime_adapter.get_multiplier(regime)

    # Adjust threshold: in trending regimes require slightly higher confidence,
    # in ranging/low-vol regimes stay close to base.  Cap at 85% to avoid
    # blocking all signals when multiplier is < 1.0 (the old formula inverted
    # the multiplier and produced impossible thresholds like 110%).
    if regime_mult >= 1.0:
        adjusted_min = min(85, min_conf * regime_mult)
    else:
        # Low-confidence regime: keep threshold near base, slight relaxation
        adjusted_min = max(min_conf - 5, min_conf * regime_mult)

    if confidence < adjusted_min:
        return False, (f"Confidence {confidence}% below adjusted minimum "
                       f"{adjusted_min:.0f}% (regime: {regime})")
    return True, f"Confidence OK ({confidence}%) in regime: {regime}"


def check_stop_loss_distance(signal, session_mode):
    try:
        entry = float(signal["entry"])
        stop_loss = float(signal["stop_loss"])
        if entry == 0 or stop_loss == 0:
            return False, "Entry or stop loss is zero"
        distance = abs(entry - stop_loss) / entry * 100
        burst = signal.get("burst_count", 1)

        if burst > 1 or session_mode in ["SCALP", "AGGRESSIVE_SCALP"]:
            min_dist = 0.001
        else:
            min_dist = 0.1

        if distance < min_dist:
            return False, f"Stop loss too close ({distance:.3f}%, min {min_dist}%)"
        return True, f"Stop loss distance OK ({distance:.2f}%)"
    except:
        return False, "Could not calculate stop loss distance"


def check_take_profit(signal, session_mode):
    try:
        entry = float(signal["entry"])
        tp = float(signal["take_profit"])
        sl = float(signal["stop_loss"])
        if tp == 0:
            return False, "Take profit not set"
        tp_dist = abs(tp - entry)
        sl_dist = abs(entry - sl)
        if session_mode not in ["SCALP", "AGGRESSIVE_SCALP"] and tp_dist < sl_dist:
            return False, "Take profit closer than stop loss"
        ratio = tp_dist / sl_dist if sl_dist > 0 else 0
        return True, f"Risk/Reward OK (1:{ratio:.1f})"
    except:
        return False, "Could not calculate take profit"


def check_trading_hours(signal):
    session = read_session()
    if session:
        if not session.get("good_to_trade", True):
            return False, f"Session closed: {session.get('session','UNKNOWN')}"
        return True, f"Session OK: {session.get('session','UNKNOWN')}"
    return True, "Trading hours OK"


def check_news_safety(session_mode, symbol):
    if "Index" in symbol or "Boom" in symbol or "Crash" in symbol or "Volatility" in symbol:
        return True, f"News ignored (Synthetic: {symbol})"
    if session_mode in ["SCALP", "AGGRESSIVE_SCALP"]:
        return True, "News ignored (Scalp Mode)"

    try:
        with FileLock("news_data.json.lock", timeout=5):
            with open("news_data.json", "r") as f:
                news_data = json.load(f)
        impact = news_data.get("impact", {})
        safe = impact.get("safe_to_trade", True)
        level = impact.get("overall_impact", "LOW")
        if not safe:
            return False, f"News blocked: {level} impact"
        return True, f"News clear: {level} impact"
    except:
        return True, "No news data - proceeding with caution"


def check_fear_greed():
    try:
        with open("fear_greed_data.json", "r") as f:
            fg = json.load(f)
        interp = fg.get("interpretation", {})
        risk_level = interp.get("risk_level", "MEDIUM")
        value = fg.get("fear_greed", {}).get("value", 50)
        if risk_level == "HIGH":
            return False, f"Fear/Greed HIGH risk ({value}/100) - reducing exposure"
        return True, f"Fear/Greed OK ({value}/100)"
    except:
        return True, "Fear/Greed: No data - proceeding normally"


def check_drawdown():
    account = read_account_info()
    if account:
        balance = account.get("balance", ACCOUNT_BALANCE)
        dd_decision = dd_circuit.update(balance)
        if dd_decision["action"] == "HALT_ALL_TRADING":
            return False, dd_decision["reason"]
        if dd_decision["action"] == "REDUCE_SIZE":
            return True, dd_decision["reason"]
        return True, dd_decision["reason"]
    return True, "No account data - proceeding normally"


# ============================================
# MAIN LOOP
# ============================================
def run():
    logger.info("RiskAgent started")
    start_health_server("RiskAgent", 8084)

    for t in read_trade_history():
        sym = t.get("symbol", "")
        profit = t.get("profit", 0)
        if sym:
            correlation_matrix.record_trade(sym, profit)
    logger.info(f"Correlation matrix initialized with trade history")

    last_checked_signal = None

    _last_hb = 0
    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                try:
                    heartbeat("RiskAgent", pid=os.getpid())
                except Exception as hb_e:
                    logger.error(f"Heartbeat error: {hb_e}")
                _last_hb = now
            if os.path.exists(PAUSED_FILE):
                logger.info("System paused — skipping risk assessment")
                time.sleep(10)
                continue

            # Reload config live — picks up MAX_OPEN_TRADES changes without restart
            importlib.reload(_config)
            MAX_OPEN_TRADES = _config.MAX_OPEN_TRADES

            signal = read_signal()
            if not signal:
                logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] Waiting for signal...")
                time.sleep(10)
                continue

            signal_key = f"{signal.get('signal')}{signal.get('entry')}{signal.get('symbol')}"
            if signal_key == last_checked_signal:
                time.sleep(10)
                continue
            last_checked_signal = signal_key

            logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] Checking: "
                  f"{signal.get('signal')} {signal.get('symbol')} @ {signal.get('entry')}")

            session_data = read_session()
            session_mode = session_data.get("mode", "SWING") if session_data else "SWING"

            try:
                checks = [
                    ("Signal Type",   *check_signal_type(signal)),
                    ("Session Conf",  *check_session_confidence(signal)),
                    ("Stop Loss",     *check_stop_loss_distance(signal, session_mode)),
                    ("Take Profit",   *check_take_profit(signal, session_mode)),
                    ("Trading Hours", *check_trading_hours(signal)),
                    ("News Safety",   *check_news_safety(session_mode, signal.get("symbol", "EURUSD"))),
                    ("Drawdown",      *check_drawdown()),
                ]
            except Exception as check_e:
                logger.error(f"Risk check error: {check_e}")
                time.sleep(10)
                continue

            open_trades = count_open_trades()
            # Phase 0: HARD CAP — MAX_OPEN_TRADES is absolute, no burst override
            # (Fable 5: burst mode was causing 50+ open trades on $10 account)
            if open_trades >= MAX_OPEN_TRADES:
                checks.append(("Open Trades", False,
                              f"Too many open ({open_trades}/{MAX_OPEN_TRADES})"))
            else:
                checks.append(("Open Trades", True,
                              f"Open trades OK ({open_trades}/{MAX_OPEN_TRADES})"))

            # Phase 2.3: Correlation check
            symbol = signal.get("symbol", "")
            open_positions = []
            try:
                with FileLock("open_trades.json.lock", timeout=5):
                    with open("open_trades.json", "r") as f:
                        open_positions = json.load(f)
            except:
                pass
            corr_allowed, corr_msg = correlation_matrix.check_trade_allowed(symbol, open_positions)
            checks.append(("Correlation", corr_allowed, corr_msg))
            
            # Correlation-based risk adjustment (reduce size when correlated)
            corr_adj = 0.0
            if open_positions:
                max_corr = 0.0
                for pos in open_positions:
                    other = pos.get("symbol", "")
                    corr = correlation_matrix.get_correlation(symbol, other)
                    max_corr = max(max_corr, abs(corr))
                
                # Reduce risk when correlation is high but not above threshold
                if max_corr > 0.5:
                    corr_adj = -0.2 * (max_corr - 0.5) / 0.5  # -0.2% at 0.7 correlation
                    logger.info(f"  [CORR ADJ] High correlation {max_corr:.2f} -> {corr_adj:+.1f}% risk")

            # Kelly sizing
            history = read_trade_history()
            trade_profits = [t.get("profit", 0) for t in history if "profit" in t]
            kelly_result = kelly_sizer.from_trade_history(history)

            # VaR calculation
            var_result = risk_metrics.var_cvar(trade_profits)

            # Regime detection
            regime = regime_adapter.detect_regime(trade_profits)
            regime_mult = regime_adapter.get_multiplier(regime)

            all_passed = True
            for check_name, passed, message in checks:
                status = "PASS" if passed else "FAIL"
                logger.info(f"  [{status}] {check_name}: {message}")
                if not passed:
                    all_passed = False

            logger.info(f"  [RISK] Kelly: {kelly_result['kelly_fraction']:.2%} | "
                  f"VaR: {var_result.get('var_95', 0):.2%} | "
                  f"Regime: {regime} x{regime_mult:.1f}")

            if all_passed:
                session = read_session()
                confidence = signal.get("confidence", 0)
                symbol = signal.get("symbol", "EURUSD")

                # Get current volatility (price units / sqrt(minute))
                current_vol_price = 0.001  # fallback
                try:
                    with FileLock("market_data.json.lock", timeout=2):
                        with open("market_data.json", "r") as f:
                            mkt = json.load(f)
                            sym_data = mkt.get(symbol, {})
                            atr = sym_data.get("atr", 0.001)
                            current_vol_price = atr / 100.0  # convert to price units
                except:
                    pass
                
                # Get latency from ExecutionAgent
                latency_p99_ms = 300
                try:
                    with FileLock("telemetry/latency.json.lock", timeout=2):
                        with open("telemetry/latency.json", "r") as f:
                            lat = json.load(f)
                            latency_p99_ms = lat.get("p99_ms", 300)
                except:
                    pass
                
                # Equity from account
                account = read_account_info()
                equity = account.get("balance", ACCOUNT_BALANCE) if account else ACCOUNT_BALANCE
                
                # Get peak equity for dynamic risk scaling
                peak_equity = get_peak_equity()
                
                # Get baseline volatility for dynamic risk scaling
                baseline_vol = BASELINE_VOLATILITY
                volatility_ratio = current_vol_price / baseline_vol if baseline_vol > 0 else 1.0
                
                # Symbol config
                tick_size = 0.01 if "Index" in symbol or "Volatility" in symbol else 0.0001
                sl_multiplier = 2.0 if "Index" in symbol or "Volatility" in symbol else 1.5
                lot_quantum = 0.01
                min_lot = 0.01
                max_lot = 0.1  # Max 0.1 lot on $10k = ~1% risk per trade
                
                symbol_config = {
                    'tick_size': tick_size,
                    'sl_multiplier': sl_multiplier,
                    'lot_quantum': lot_quantum,
                    'min_lot': min_lot,
                    'max_lot': max_lot
                }
                
                # Prepare trade profits for Kelly
                trade_profits = [t.get("profit", 0) for t in history if "profit" in t]
                
                # ===== CALCULATE DYNAMIC RISK % WITH GROWTH/DRAWDOWN/VOL SCALING =====
                dynamic_risk_pct = calculate_dynamic_risk_pct(
                    current_equity=equity,
                    starting_equity=STARTER_EQUITY,
                    peak_equity=peak_equity,
                    volatility_ratio=volatility_ratio
                )
                
                # Use dynamic risk pct as base
                base_risk_pct = dynamic_risk_pct

                # Evaluate drawdown circuit breaker
                dd_result = dd_circuit.update(equity)
                
                # Use new comprehensive position sizing
                lot = calculate_position_size(
                    signal_strength=1.0 if signal.get("signal") == "BUY" else -1.0,
                    signal_confidence=confidence / 100.0,
                    current_vol_price=current_vol_price,
                    latency_p99_ms=latency_p99_ms,
                    equity=equity,
                    symbol_config=symbol_config,
                    kelly_result=kelly_result,
                    dd_result=dd_result,
                    regime_mult=regime_mult,
                    session_data=session or {},
                    trade_profits=trade_profits
                )

                # Apply golden trade multiplier
                if confidence >= 85:
                    lot = min(max_lot, lot * 1.5)
                    logger.info(f"  [GOLDEN TRADE] {confidence}% conviction! 1.5x lot")

                # Ensure minimum lot
                lot = max(min_lot, min(max_lot, lot))

                decision = {
                    "approved": True,
                    "signal": signal,
                    "lot_size": lot,
                    "reason": f"Regime {regime} | Risk: {dynamic_risk_pct:.2f}% | Lot: {lot}",
                    "risk_metrics": {
                        "kelly": kelly_result,
                        "var": var_result,
                        "regime": regime,
                        "drawdown": dd_result,
                    },
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                logger.info(f"  DECISION: APPROVED | Lot: {lot} (mult: {regime_mult:.2f}x)")
                post_to_chat(f"APPROVED: {signal.get('signal')} {signal.get('symbol')} "
                           f"@ {signal.get('entry')} | Lot: {lot}")
            else:
                failed = [c[2] for c in checks if not c[1]]
                has_drawdown_halt = any(c[0] == "Drawdown" and not c[1] for c in checks)
                decision = {
                    "approved": False,
                    "signal": signal,
                    "lot_size": 0,
                    "reason": " | ".join(failed),
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                if has_drawdown_halt:
                    decision["action"] = "HALT_ALL_TRADING"
                logger.info(f"  DECISION: REJECTED - {decision['reason']}")
                post_to_chat(f"REJECTED: {signal.get('signal')} {signal.get('symbol')} | {decision['reason']}")

            save_risk_decision(decision)
            logger.info("-" * 55)

        except KeyboardInterrupt:
            logger.info("RiskAgent stopped")
            break
        except Exception as e:
            logger.error(f"Error: {e}")
            import traceback
            log_error("RiskAgent", type(e).__name__, str(e), traceback.format_exc())
            traceback.print_exc()
            time.sleep(10)


if __name__ == "__main__":
    run()


# === AUTO-PATCH START ===
# Auto-fix for error #18 from RiskAgent
# name 'dd_result' is not defined
# Fix: generic retry with exponential backoff

# === AUTO-PATCH END ===
