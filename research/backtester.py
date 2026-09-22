# ============================================
# BACKTESTING ENGINE - Vectorized Backtester
# Pure pandas/numpy - no MT5 dependency
# Walk-forward optimization, Sharpe/Sortino
# CSV data import, Monte Carlo simulation
# ============================================

import pandas as pd
import numpy as np
from typing import Optional, Callable, Dict, Tuple
from dataclasses import dataclass
from pathlib import Path
import json
import logging

logger = logging.getLogger(__name__)

@dataclass
class BacktestConfig:
    initial_capital: float = 10000.0
    commission_pct: float = 0.0
    slippage_pct: float = 0.0
    risk_free_rate: float = 0.0
    trading_days_per_year: int = 365
    min_periods: int = 30

def calculate_metrics(equity_curve: pd.Series, config: BacktestConfig) -> Dict[str, float]:
    if len(equity_curve) < config.min_periods:
        return {"sharpe": 0, "sortino": 0, "calmar": 0, "mdd": 0,
                "profit_factor": 0, "win_rate": 0, "total_return": 0}

    returns = equity_curve.pct_change().dropna()
    if len(returns) == 0:
        return {"sharpe": 0, "sortino": 0, "calmar": 0, "mdd": 0,
                "profit_factor": 0, "win_rate": 0, "total_return": 0}

    annual_return = returns.mean() * config.trading_days_per_year
    annual_vol = returns.std() * np.sqrt(config.trading_days_per_year)

    downside = returns[returns < 0]
    downside_std = downside.std() * np.sqrt(config.trading_days_per_year) if len(downside) > 0 else 0

    rolling_max = equity_curve.cummax()
    drawdown = (equity_curve - rolling_max) / rolling_max
    max_dd = abs(drawdown.min())

    total_return = (equity_curve.iloc[-1] / config.initial_capital - 1) * 100

    wins = returns[returns > 0]
    losses = returns[returns < 0]
    win_rate = len(wins) / len(returns) * 100 if len(returns) > 0 else 0
    profit_factor = abs(wins.sum() / losses.sum()) if len(losses) > 0 and losses.sum() != 0 else float('inf')

    sharpe = (annual_return - config.risk_free_rate) / annual_vol if annual_vol > 0 else 0
    sortino = (annual_return - config.risk_free_rate) / downside_std if downside_std > 0 else 0
    calmar = annual_return / max_dd * 100 if max_dd > 0 else 0

    return {
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "calmar": round(calmar, 3),
        "mdd": round(max_dd * 100, 2),
        "profit_factor": round(profit_factor, 2),
        "win_rate": round(win_rate, 1),
        "total_return": round(total_return, 2),
        "total_trades": int((returns != 0).sum()),
    }


class Backtester:
    def __init__(self, data: pd.DataFrame,
                 signal_func: Callable[[pd.DataFrame], pd.Series],
                 config: Optional[BacktestConfig] = None):
        if 'close' not in data.columns:
            raise ValueError("Data must contain 'close' column")

        self.data = data.copy()
        self.signal_func = signal_func
        self.config = config or BacktestConfig()
        self.results = None

    def run(self) -> Dict:
        signals = self.signal_func(self.data)
        if isinstance(signals, pd.DataFrame):
            signals = signals.iloc[:, 0]
        signals = signals.fillna(0).clip(-1, 1)

        daily_returns = self.data['close'].pct_change().fillna(0)
        positions = signals.shift(1).fillna(0)

        gross_pnl = positions * daily_returns

        trade_changes = positions.diff().abs().fillna(0)
        trade_cost = trade_changes * self.config.commission_pct / 100
        slippage = np.abs(positions.diff().fillna(0)) * (self.config.slippage_pct / 100)
        slippage = slippage * daily_returns.abs()

        net_return = gross_pnl - trade_cost - slippage.fillna(0)
        equity = self.config.initial_capital * (1 + net_return).cumprod()

        metrics = calculate_metrics(equity, self.config)

        self.results = {
            "equity_curve": equity,
            "returns": net_return,
            "signals": signals,
            "metrics": metrics,
            "config": {
                "initial_capital": self.config.initial_capital,
                "commission_pct": self.config.commission_pct,
                "slippage_pct": self.config.slippage_pct
            }
        }
        return self.results

    def summary(self) -> str:
        if not self.results:
            return "No results - run backtest first"
        m = self.results['metrics']
        return (
            f"Backtest Results:\n"
            f"  Return: {m['total_return']}% | Sharpe: {m['sharpe']} | Sortino: {m['sortino']}\n"
            f"  Max DD: {m['mdd']}% | Win Rate: {m['win_rate']}% | Profit Factor: {m['profit_factor']}\n"
            f"  Trades: {m['total_trades']} | Calmar: {m['calmar']}"
        )


def load_csv_data(filepath: str, date_col: str = 'time') -> Optional[pd.DataFrame]:
    path = Path(filepath)
    if not path.exists():
        logger.error(f"File not found: {filepath}")
        return None

    try:
        df = pd.read_csv(path)
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col])
            df.set_index(date_col, inplace=True)
        df.sort_index(inplace=True)
        logger.info(f"Loaded {len(df)} rows from {filepath}")
        return df
    except Exception as e:
        logger.error(f"Error loading {filepath}: {e}")
        return None


def walk_forward(data: pd.DataFrame,
                 signal_func: Callable[[pd.DataFrame], pd.Series],
                 train_pct: float = 0.7, window_size: int = 500,
                 step_size: int = 100,
                 config: Optional[BacktestConfig] = None) -> Dict:
    if not config:
        config = BacktestConfig()

    all_equity = []
    all_returns = []
    periods = 0

    for start in range(0, len(data) - window_size, step_size):
        train_end = start + int(window_size * train_pct)
        test_end = start + window_size

        if test_end > len(data):
            break

        train_data = data.iloc[start:train_end]
        test_data = data.iloc[train_end:test_end]

        bt_train = Backtester(train_data, signal_func, config)
        bt_train.run()

        bt_test = Backtester(test_data, signal_func, config)
        test_result = bt_test.run()

        if test_result:
            all_equity.append(test_result['equity_curve'])
            all_returns.append(test_result['returns'])
            periods += 1

    if not all_equity:
        return {"error": "No walk-forward periods completed"}

    combined_returns = pd.concat(all_returns).sort_index()
    combined_equity = config.initial_capital * (1 + combined_returns).cumsum()

    metrics = calculate_metrics(combined_equity, config)

    return {
        "metrics": metrics,
        "equity_curve": combined_equity,
        "periods_completed": periods,
        "config": {
            "initial_capital": config.initial_capital,
            "commission_pct": config.commission_pct,
            "slippage_pct": config.slippage_pct
        }
    }


def monte_carlo(equity_curve: pd.Series, n_simulations: int = 1000,
                n_days: int = 252) -> Dict:
    returns = equity_curve.pct_change().dropna()
    if len(returns) < 10:
        return {"error": "Insufficient data for Monte Carlo"}

    mu = returns.mean()
    sigma = returns.std()
    last_price = equity_curve.iloc[-1]

    simulations = []
    for _ in range(n_simulations):
        sim_returns = np.random.normal(mu, sigma, n_days)
        sim_equity = last_price * (1 + sim_returns).cumprod()
        simulations.append(sim_equity)

    sim_array = np.array(simulations)
    final_values = sim_array[:, -1]

    return {
        "median_final": float(np.median(final_values)),
        "mean_final": float(np.mean(final_values)),
        "std_final": float(np.std(final_values)),
        "percentile_5": float(np.percentile(final_values, 5)),
        "percentile_95": float(np.percentile(final_values, 95)),
        "prob_profit": float(np.mean(final_values > last_price) * 100),
        "max_drawdown_median": float(np.median([
            np.min((pd.Series(s).cummax() - pd.Series(s)) / pd.Series(s).cummax())
            for s in simulations
        ]) * 100),
    }


def generate_sample_data(days: int = 365, start_price: float = 1.1000,
                         vol: float = 0.001) -> pd.DataFrame:
    dates = pd.date_range(end=pd.Timestamp.now(), periods=days, freq='D')
    np.random.seed(42)
    prices = start_price * np.exp(np.cumsum(np.random.randn(days) * vol))
    return pd.DataFrame({
        'open': prices * (1 + np.random.randn(days) * 0.002),
        'high': prices * (1 + abs(np.random.randn(days) * 0.004)),
        'low': prices * (1 - abs(np.random.randn(days) * 0.004)),
        'close': prices,
        'volume': np.random.randint(1000, 10000, days),
    }, index=dates)


def simple_ma_crossover(data: pd.DataFrame, fast: int = 10,
                        slow: int = 30) -> pd.Series:
    ma_fast = data['close'].rolling(fast).mean()
    ma_slow = data['close'].rolling(slow).mean()
    signals = pd.Series(0, index=data.index)
    signals[ma_fast > ma_slow] = 1
    signals[ma_fast < ma_slow] = -1
    return signals


if __name__ == "__main__":
    print("=" * 55)
    print("BACKTESTER - Self Test")
    print("=" * 55)

    df = generate_sample_data(200)
    print(f"Sample data: {len(df)} days")

    bt = Backtester(df, lambda d: simple_ma_crossover(d, 10, 30))
    result = bt.run()
    print(bt.summary())

    wf = walk_forward(df, lambda d: simple_ma_crossover(d, 10, 30))
    if "metrics" in wf:
        print(f"\nWalk-Forward: Sharpe={wf['metrics']['sharpe']}, "
              f"Return={wf['metrics']['total_return']}%")

    mc = monte_carlo(result['equity_curve'], n_simulations=100)
    if "prob_profit" in mc:
        print(f"\nMonte Carlo: P(Profit)={mc['prob_profit']:.1f}%")
