"""Monthly momentum rotation.

At the close of the first trading day of each month, rank all tickers by their return over
the lookback (default about 6 months, 126 trading days) and hold the top 3,
one third of the account each. With the absolute filter on, a ticker is only
bought if its own return is positive; otherwise that third stays in cash.
Give it a list of at least 4 tickers so there is something to choose from.
"""

import pandas as pd

from .base import Strategy, calendar


class MomentumTop3(Strategy):
    name = "momentum_top3"
    description = "Each month hold the 3 tickers with the best 6-month return."
    default_params = {"lookback": 126, "top_n": 3, "absolute": True}
    param_grid = {"lookback": [63, 126, 252], "absolute": [True, False]}

    def target_weights(self, data):
        p = self.params
        dates = calendar(data)
        closes = pd.DataFrame({t: df["Close"] for t, df in data.items()}).reindex(dates).ffill()
        mom = closes / closes.shift(p["lookback"]) - 1
        # Decide at the close of the first trading day of each month. This is
        # knowable on the day itself, so the live scan behaves like the backtest.
        month = pd.Series(dates.to_period("M"), index=dates)
        rebalance = month != month.shift(1)

        weights = pd.DataFrame(float("nan"), index=dates, columns=closes.columns)
        for d in dates[rebalance.to_numpy()]:
            row = mom.loc[d].dropna()
            row = row[closes.loc[d, row.index].notna()]
            w = pd.Series(0.0, index=closes.columns)
            if len(row):
                top = row.sort_values(ascending=False).head(p["top_n"])
                if p["absolute"]:
                    top = top[top > 0]
                w[top.index] = 1.0 / p["top_n"]
            weights.loc[d] = w
        return weights.ffill().fillna(0.0)


STRATEGY = MomentumTop3
