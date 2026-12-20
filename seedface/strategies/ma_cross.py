"""Moving average cross ("golden cross").

Hold the stock while its fast moving average (default 50 days) is above its
slow moving average (default 200 days). Sell when it drops below.
"""

from ..indicators import sma
from .base import SignalStrategy


class MACross(SignalStrategy):
    name = "ma_cross"
    description = "Hold while the 50-day average is above the 200-day average."
    default_params = {"fast": 50, "slow": 200}
    param_grid = {"fast": [20, 50, 100], "slow": [150, 200, 250]}

    @staticmethod
    def valid_params(p):
        return p["fast"] < p["slow"]

    def signal(self, df):
        fast = sma(df["Close"], self.params["fast"])
        slow = sma(df["Close"], self.params["slow"])
        return (fast > slow).astype(float).where(slow.notna(), 0.0)


STRATEGY = MACross
