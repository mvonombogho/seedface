"""Buy and hold: the baseline every other strategy has to beat.

Splits the account equally across the tickers on the first day and never
trades again.
"""

from .base import SignalStrategy


class BuyHold(SignalStrategy):
    name = "buy_hold"
    description = "Buy every ticker on day one in equal slices and hold (the baseline)."

    def signal(self, df):
        return (df["Close"] > 0).astype(float)


STRATEGY = BuyHold
