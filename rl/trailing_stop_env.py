import numpy as np
from typing import Optional


class TrailingStopEnv:
    def __init__(self, price_history: list, atr_history: list, regime_history: list):
        self.prices = np.array(price_history)
        self.atrs = np.array(atr_history)
        self.regimes = np.array(regime_history)
        self.position = 0
        self.entry_price = 0.0
        self.trail_distance = 0.0
        self.best_price = 0.0
        self.pnl = 0.0
        self.step_idx = 0

    def reset(self):
        self.position = 0
        self.entry_price = 0.0
        self.trail_distance = 0.0
        self.best_price = 0.0
        self.pnl = 0.0
        self.step_idx = 0
        return self._get_state()

    def _get_state(self):
        return np.array([
            self.prices[self.step_idx] if self.step_idx < len(self.prices) else 0,
            self.pnl,
            self.atrs[self.step_idx] if self.step_idx < len(self.atrs) else 0,
            self.regimes[self.step_idx] if self.step_idx < len(self.regimes) else 0,
            self.trail_distance,
        ])

    def step(self, action: int):
        if self.step_idx >= len(self.prices) - 1:
            return self._get_state(), 0, True, {}

        price = self.prices[self.step_idx]
        atr = self.atrs[self.step_idx]
        self.step_idx += 1
        next_price = self.prices[self.step_idx]

        reward = 0
        done = False

        if self.position == 0:
            if action == 1:
                self.position = 1
                self.entry_price = price
                self.best_price = price
                self.trail_distance = atr * 2.0
        else:
            self.best_price = max(self.best_price, price)
            if action == 0:
                self.trail_distance = max(self.trail_distance * 0.95, atr * 1.5)
            elif action == 2:
                self.trail_distance = min(self.trail_distance * 1.05, atr * 4.0)

            stop_level = self.best_price - self.trail_distance
            if price <= stop_level:
                self.pnl = price - self.entry_price
                reward = self.pnl
                self.position = 0
                done = True

        return self._get_state(), reward, done, {}
