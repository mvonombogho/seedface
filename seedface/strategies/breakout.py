"""Donchian channel breakout (the classic "turtle" style rule).

Buy when the close breaks above the highest high of the previous 20 days.
Sell when the close falls below the lowest low of the previous 10 days.
"""

from ..indicators import highest, lowest
from .base import SignalStrategy, stateful_signal


class Breakout(SignalStrategy):
    name = "breakout"
    description = "Buy a close above the 20-day high; sell a close below the 10-day low."
    default_params = {"entry": 20, "exit": 10}
    param_grid = {"entry": [20, 55], "exit": [10, 20]}

    def signal(self, df):
        p = self.params
        entry = df["Close"] > highest(df["High"], p["entry"])
        exit_ = df["Close"] < lowest(df["Low"], p["exit"])
        return stateful_signal(entry, exit_)


STRATEGY = Breakout
