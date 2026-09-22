import numpy as np
import pandas as pd
import logging
import sys
import os
from datetime import datetime, timedelta
from typing import Optional, Callable

# Add parent directory to path for position_sizing import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from position_sizing import BacktestPositionSizer, calculate_position_size, KellySizer, RiskMetrics, DrawdownCircuitBreaker, RegimeAdapter

logger = logging.getLogger(__name__)

class BacktestEngine:
    def __init__(self, initial_balance=10000.0, commission_pct=0.0001, slippage_bps=0.5):
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.equity = initial_balance
        self.commission_pct = commission_pct
        self.slippage_bps = slippage_bps
        self.trades = []
        self.equity_curve = []
        
        # Position sizer for live/backtest parity
        self.position_sizer = BacktestPositionSizer(initial_balance)

    def run(self, symbol: str, strategy_fn: Callable, df: pd.DataFrame,
            params: dict = None, latency_ms: float = 300.0) -> dict:
        df = df.sort_values("time").reset_index(drop=True)
        position = None
        self.balance = self.initial_balance
        self.trades = []
        self.equity_curve = [self.initial_balance]
        
        # Reset position sizer
        self.position_sizer = BacktestPositionSizer(self.initial_balance)

        for i in range(len(df)):
            bar = df.iloc[i]
            history = df.iloc[max(0, i - 100):i + 1]

            signal = strategy_fn(symbol=symbol, bar=bar.to_dict(), history=history, params=params or {})

            if position:
                pos = position
                exit_price = None
                exit_reason = None

                if pos["direction"] == "BUY":
                    if bar["low"] <= pos["sl"]:
                        exit_price = pos["sl"]
                        exit_reason = "SL"
                    elif bar["high"] >= pos["tp"]:
                        exit_price = pos["tp"]
                        exit_reason = "TP"
                else:
                    if bar["high"] >= pos["sl"]:
                        exit_price = pos["sl"]
                        exit_reason = "SL"
                    elif bar["low"] <= pos["tp"]:
                        exit_price = pos["tp"]
                        exit_reason = "TP"

                if exit_price is not None:
                    self._close_trade(pos, exit_price, bar["time"], exit_reason)
                    position = None

            if signal["signal"] != "HOLD" and position is None:
                slip = np.random.uniform(-self.slippage_bps, self.slippage_bps) / 10000
                fill_price = signal["entry"] * (1 + slip) if signal["signal"] == "BUY" else signal["entry"] * (1 - slip)
                
                # Calculate current volatility from ATR (need to compute from bar)
                current_vol = bar.get("atr", 0.001) / 100.0 if "atr" in bar else 0.001
                
                # Get latency p99 (simulated for backtest)
                latency_ms = latency_ms
                
                # Equity for position sizing
                equity = self.equity
                
                # Symbol config
                tick_size = 0.01 if "Index" in symbol or "Volatility" in symbol else 0.0001
                sl_multiplier = 2.0 if "Index" in symbol or "Volatility" in symbol else 1.5
                lot_quantum = 0.01
                min_lot = 0.01
                max_lot = 1.0
                
                symbol_config = {
                    'tick_size': tick_size,
                    'sl_multiplier': sl_multiplier,
                    'lot_quantum': lot_quantum,
                    'min_lot': min_lot,
                    'max_lot': max_lot
                }
                
                # Prepare trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                
                # Use live RiskAgent sizing logic for backtest/live parity
                from risk_agent import calculate_position_size
                from risk_agent import KellySizer, RiskMetrics, DrawdownCircuitBreaker, RegimeAdapter
                from config import (KELLY_MAX_FRACTION, KELLY_USE_FRACTIONAL, KELLY_FRACTIONAL_FACTOR,
                                    DRAWDOWN_HALT_PERCENT, DRAWDOWN_REDUCE_PERCENT,
                                    RISK_PER_TRADE_DYNAMIC, TARGET_BALANCE)
                
                kelly_sizer = KellySizer(
                    max_fraction=0.25,
                    use_fractional=True,
                    fractional_factor=0.5
                )
                risk_metrics = RiskMetrics(confidence=0.95, lookback_days=30)
                dd_circuit = DrawdownCircuitBreaker(
                    halt_at=15.0,
                    reduce_at=5.0
                )
                regime_adapter = RegimeAdapter()
                
                # Get trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                kelly_result = KellySizer(
                    max_fraction=0.25,
                    use_fractional=True,
                    fractional_factor=0.5
                ).from_trade_history([{"profit": p} for p in trade_profits])
                
                # VaR calculation
                trade_profits_list = [t.get("profit", 0) for t in self.trades if "pnl" in t]
                var_result = RiskMetrics(confidence=0.95, lookback_days=30).var_cvar(trade_profits_list)
                
                # Regime detection
                regime_adapter = RegimeAdapter()
                regime = regime_adapter.detect_regime(trade_profits_list)
                regime_mult = RegimeAdapter().get_multiplier(regime)
                
                # Drawdown circuit breaker
                dd_circuit = DrawdownCircuitBreaker(halt_at=15.0, reduce_at=5.0)
                dd_result = dd_circuit.update(self.equity)
                
                # Session data
                session_data = {"lot_multiplier": 1.0}
                
                # Symbol config
                tick_size = 0.01
                sl_multiplier = 2.0
                lot_quantum = 0.01
                min_lot = 0.01
                max_lot = 1.0
                symbol_config = {
                    'tick_size': 0.01,
                    'sl_multiplier': 2.0,
                    'lot_quantum': 0.01,
                    'min_lot': 0.01,
                    'max_lot': 1.0
                }
                
                # Get current volatility from ATR
                current_vol_price = 0.001
                try:
                    atr = bar.get("atr", 0.001)
                    current_vol_price = atr / 100.0
                except:
                    current_vol_price = 0.001
                
                # Get latency
                latency_p99_ms = latency_ms
                
                # Equity
                equity = self.equity
                
                # Symbol config
                symbol_config = {
                    'tick_size': 0.01,
                    'sl_multiplier': 2.0,
                    'lot_quantum': 0.01,
                    'min_lot': 0.01,
                    'max_lot': 1.0
                }
                
                # Get trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                
                # Kelly sizing
                kelly_sizer = KellySizer(
                    max_fraction=0.25,
                    use_fractional=True,
                    fractional_factor=0.5
                )
                kelly_result = kelly_sizer.from_trade_history(
                    [{"profit": p} for p in trade_profits]
                )
                
                # VaR calculation
                var_result = RiskMetrics(confidence=0.95, lookback_days=30).var_cvar(trade_profits)
                
                # Regime detection
                regime_adapter = RegimeAdapter()
                regime = regime_adapter.detect_regime(trade_profits)
                regime_mult = RegimeAdapter().get_multiplier(regime)
                
                # Drawdown circuit breaker
                dd_circuit = DrawdownCircuitBreaker(halt_at=15.0, reduce_at=5.0)
                dd_result = dd_circuit.update(self.equity)
                
                # Session data
                session_data = {"lot_multiplier": 1.0}
                
                # Symbol config
                symbol_config = {
                    'tick_size': 0.01,
                    'sl_multiplier': 2.0,
                    'lot_quantum': 0.01,
                    'min_lot': 0.01,
                    'max_lot': 1.0
                }
                
                # Get trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                
                # Use live RiskAgent sizing logic for backtest/live parity
                from risk_agent import calculate_position_size
                
                signal_strength = 1.0 if signal.get("signal") == "BUY" else -1.0
                signal_confidence = signal.get("confidence", 80) / 100.0
                current_vol_price = bar.get("atr", 0.001) / 100.0 if "atr" in bar else 0.001
                latency_p99_ms = latency_ms
                equity = self.equity
                
                symbol_config = {
                    'tick_size': 0.01,
                    'sl_multiplier': 2.0,
                    'lot_quantum': 0.01,
                    'min_lot': 0.01,
                    'max_lot': 1.0
                }
                
                # Prepare trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                
                # Use live RiskAgent sizing logic for backtest/live parity
                from risk_agent import calculate_position_size
                from risk_agent import KellySizer, RiskMetrics, DrawdownCircuitBreaker, RegimeAdapter
                from config import (KELLY_MAX_FRACTION, KELLY_USE_FRACTIONAL, KELLY_FRACTIONAL_FACTOR,
                                    DRAWDOWN_HALT_PERCENT, DRAWDOWN_REDUCE_PERCENT,
                                    RISK_PER_TRADE_DYNAMIC, TARGET_BALANCE)
                
                kelly_sizer = KellySizer(
                    max_fraction=0.25,
                    use_fractional=True,
                    fractional_factor=0.5
                )
                risk_metrics = RiskMetrics(confidence=0.95, lookback_days=30)
                dd_circuit = DrawdownCircuitBreaker(
                    halt_at=15.0,
                    reduce_at=5.0
                )
                regime_adapter = RegimeAdapter()
                
                # Prepare trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                kelly_result = kelly_sizer.from_trade_history(
                    [{"profit": p} for p in trade_profits]
                )
                
                # VaR calculation
                var_result = risk_metrics.var_cvar(trade_profits)
                
                # Regime detection
                regime = regime_adapter.detect_regime(trade_profits)
                regime_mult = regime_adapter.get_multiplier(regime)
                
                # Drawdown circuit breaker
                dd_circuit = DrawdownCircuitBreaker(halt_at=15.0, reduce_at=5.0)
                dd_result = dd_circuit.update(self.equity)
                
                # Session data
                session_data = {"lot_multiplier": 1.0}
                
                # Symbol config
                tick_size = 0.01
                sl_multiplier = 2.0
                lot_quantum = 0.01
                min_lot = 0.01
                max_lot = 1.0
                
                symbol_config = {
                    'tick_size': tick_size,
                    'sl_multiplier': sl_multiplier,
                    'lot_quantum': lot_quantum,
                    'min_lot': min_lot,
                    'max_lot': max_lot
                }
                
                # Get trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                
                # Use live RiskAgent sizing logic for backtest/live parity
                from risk_agent import calculate_position_size
                
                signal_strength = 1.0 if signal.get("signal") == "BUY" else -1.0
                signal_confidence = signal.get("confidence", 80) / 100.0
                current_vol_price = bar.get("atr", 0.001) / 100.0 if "atr" in bar else 0.001
                latency_p99_ms = latency_ms
                equity = self.equity
                
                symbol_config = {
                    'tick_size': 0.01,
                    'sl_multiplier': 2.0,
                    'lot_quantum': 0.01,
                    'min_lot': 0.01,
                    'max_lot': 1.0
                }
                
                # Prepare trade profits for Kelly
                trade_profits = [t.get("pnl", 0) for t in self.trades if "pnl" in t]
                
                # Use live RiskAgent sizing logic for backtest/live parity
                from risk_agent import calculate_position_size
                lot_size = calculate_position_size(
                    signal_strength=signal_strength,
                    signal_confidence=signal_confidence,
                    current_vol_price=current_vol_price,
                    latency_p99_ms=latency_p99_ms,
                    equity=equity,
                    symbol_config=symbol_config,
                    kelly_result=kelly_result,
                    dd_result=dd_result,
                    regime_mult=regime_mult,
                    session_data=session_data,
                    trade_profits=trade_profits
                )
                
                position = {
                    "direction": signal["signal"],
                    "entry": fill_price,
                    "sl": signal["stop_loss"],
                    "tp": signal["take_profit"],
                    "size": lot_size,
                    "entry_time": bar["time"],
                }

            self.equity_curve.append(self.balance)

        return self._calculate_metrics()

    def _close_trade(self, position, exit_price, exit_time, reason):
        pnl_raw = (exit_price - position["entry"]) if position["direction"] == "BUY" else (position["entry"] - exit_price)
        commission = abs(exit_price - position["entry"]) * position["size"] * self.commission_pct * 100000
        pnl = pnl_raw * position["size"] * 100000 - commission
        self.balance += pnl
        
        # Record in position sizer for Kelly/drawdown tracking
        self.position_sizer.update_balance(self.balance)
        self.position_sizer.record_trade(pnl)
        
        self.trades.append({
            "direction": position["direction"],
            "entry": position["entry"],
            "exit": exit_price,
            "pnl": pnl,
            "pnl_pts": pnl_raw * 10000,
            "reason": reason,
            "entry_time": position["entry_time"],
            "exit_time": exit_time,
        })

    def run_walk_forward(self, symbol: str, strategy_fn: Callable, df: pd.DataFrame,
                         train_months: int = 3, test_months: int = 1,
                         params: dict = None) -> list:
        df = df.sort_values("time").reset_index(drop=True)
        total_days = (df["time"].iloc[-1] - df["time"].iloc[0]).days
        train_days = int(len(df) * train_months * 30 / total_days)
        test_days = int(len(df) * test_months * 30 / total_days)

        results = []
        for start in range(0, len(df) - train_days - test_days, test_days):
            test_df = df.iloc[start + train_days:start + train_days + test_days]
            result = self.run(symbol, strategy_fn, test_df, params)
            result["window"] = f"{start}-{start + train_days + test_days}"
            results.append(result)

        return results

    def _calculate_metrics(self) -> dict:
        if not self.trades:
            return {"total_trades": 0, "win_rate": 0, "profit": 0, "sharpe": 0}

        pnls = [t["pnl"] for t in self.trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]

        return {
            "total_trades": len(self.trades),
            "win_rate": len(wins) / len(self.trades) * 100,
            "profit": sum(pnls),
            "avg_win": np.mean(wins) if wins else 0,
            "avg_loss": np.mean(losses) if losses else 0,
            "profit_factor": abs(sum(wins) / sum(losses)) if sum(losses) != 0 else float("inf"),
            "sharpe": (np.mean(pnls) / np.std(pnls)) * np.sqrt(252) if np.std(pnls) > 0 else 0,
            "max_drawdown": self._max_dd(),
            "total_commission": sum(abs(t["pnl"]) * self.commission_pct for t in self.trades),
        }

    def _max_dd(self) -> float:
        curve = np.array(self.equity_curve)
        peak = np.maximum.accumulate(curve)
        dd = (peak - curve) / peak
        return float(np.max(dd)) * 100 if len(dd) > 0 else 0
