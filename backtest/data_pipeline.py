import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from logging_setup import setup_logger

logger = setup_logger("DataPipeline")


def fetch_price_history(symbol: str, days: int = 90, timeframe: str = "M15") -> pd.DataFrame:
    import MetaTrader5 as mt5
    tf_map = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}
    mt5_tf = getattr(mt5, f"TIMEFRAME_{timeframe}", mt5.TIMEFRAME_M15)
    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, days * 1440 // tf_map.get(timeframe, 15))
    if rates is None or len(rates) < 20:
        logger.warning(f"Insufficient data for {symbol}")
        return pd.DataFrame()
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df["symbol"] = symbol
    return df


def compute_metrics(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    df = df.copy()
    df["returns"] = df["close"].pct_change().fillna(0)
    total_return = (df["close"].iloc[-1] / df["close"].iloc[0]) - 1
    sharpe = np.sqrt(252) * df["returns"].mean() / df["returns"].std() if df["returns"].std() > 0 else 0
    sortino = np.sqrt(252) * df["returns"].mean() / df[df["returns"] < 0]["returns"].std() if df[df["returns"] < 0]["returns"].std() > 0 else 0
    cum_max = df["close"].cummax()
    dd = (df["close"] - cum_max) / cum_max
    max_dd = dd.min()
    win_rate = (df["returns"] > 0).mean()
    return {
        "total_return": round(total_return * 100, 2),
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "max_drawdown": round(max_dd * 100, 2),
        "win_rate": round(win_rate * 100, 1),
        "volatility": round(df["returns"].std() * 100, 2),
    }
