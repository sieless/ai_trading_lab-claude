import numpy as np
from typing import Optional


def run_monte_carlo(returns: list, num_simulations: int = 5000,
                    initial_balance: float = 10.0, risk_per_trade: float = 0.01,
                    num_trades: int = 100) -> dict:
    if len(returns) < 10:
        return {"error": "Insufficient return data", "ror_95_ci": None}

    arr = np.array(returns)
    np.random.seed(42)

    final_balances = []
    for _ in range(num_simulations):
        sampled = np.random.choice(arr, size=num_trades, replace=True)
        balance = initial_balance
        for r in sampled:
            balance += balance * risk_per_trade * r
        final_balances.append(balance)

    final = np.array(final_balances)
    losers = np.sum(final < initial_balance)
    ror = losers / num_simulations
    ci_lower = np.percentile(final, 2.5)
    ci_upper = np.percentile(final, 97.5)

    return {
        "ror": round(float(ror), 4),
        "median_final": round(float(np.median(final)), 2),
        "ci_95_lower": round(float(ci_lower), 2),
        "ci_95_upper": round(float(ci_upper), 2),
        "simulations": num_simulations,
        "trades_per_sim": num_trades,
        "ror_target_met": ror < 0.001,
    }
