from typing import Callable
from logging_setup import setup_logger

logger = setup_logger("WalkForward")


def walk_forward_test(df, strategy_fn: Callable, train_days: int = 90,
                      test_days: int = 30, roll_days: int = 30):
    from .data_pipeline import compute_metrics
    results = []
    start = 0
    step = test_days * 1440 // 15

    while start + train_days + test_days < len(df):
        train = df.iloc[start:start + train_days]
        test = df.iloc[start + train_days:start + train_days + test_days]

        try:
            strategy_fn(train)
            test_metrics = compute_metrics(test)
            results.append(test_metrics)
            logger.info(f"Window {len(results)}: Sharpe={test_metrics.get('sharpe', 'N/A')}")
        except Exception as e:
            logger.error(f"Walk-forward window failed: {e}")

        start += step

    if not results:
        return {"error": "No windows completed"}

    avg_metrics = {}
    for key in results[0]:
        vals = [r[key] for r in results if key in r]
        if vals:
            avg_metrics[key] = round(sum(vals) / len(vals), 3)
    avg_metrics["windows"] = len(results)
    return avg_metrics
