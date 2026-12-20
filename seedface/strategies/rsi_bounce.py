"""RSI bounce in an uptrend.

Buy a dip: when RSI(14) falls below 30 while the price is still above its
200-day average (so the long-term trend is up). Sell when RSI recovers above
55, or if the price closes below the 200-day average.
"""

from ..indicators import rsi, sma
from .base import SignalStrategy, stateful_signal


class RSIBounce(SignalStrategy):
    name = "rsi_bounce"
    description = "Buy when RSI(14) < 30 above the 200-day average; sell when RSI > 55."
    default_params = {"period": 14, "entry": 30, "exit": 55, "trend": 200}
    param_grid = {"entry": [25, 30, 35], "exit": [50, 55, 65]}

    def signal(self, df):
        p = self.params
        close = df["Close"]
        r = rsi(close, p["period"])
        trend = sma(close, p["trend"])
        uptrend = close > trend
        entry = (r < p["entry"]) & uptrend
        exit_ = (r > p["exit"]) | (close < trend)
        return stateful_signal(entry, exit_)


STRATEGY = RSIBounce
