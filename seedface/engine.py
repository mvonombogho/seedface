"""The backtest engine.

How a day works:
1. The strategy's target weights from yesterday's close are known.
2. At today's OPEN, any ticker whose target changed is traded toward its
   target, using the open price made worse by slippage, minus commission.
   Sells happen before buys so the cash is there.
3. At today's CLOSE the account is valued.

Positions are only resized when the target weight changes, so a held stock is
left alone as its price drifts (no daily rebalancing churn). Fractional shares
are allowed to keep the maths simple. Long-only for now.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .strategies.base import Strategy, calendar


@dataclass
class Costs:
    commission: float = 1.0        # USD per order
    commission_bps: float = 0.0    # extra, as basis points of order value
    slippage_bps: float = 5.0      # fill this many bps worse than the open

    def fee(self, value: float) -> float:
        return self.commission + abs(value) * self.commission_bps / 1e4


@dataclass
class Trade:
    ticker: str
    entry_date: pd.Timestamp
    exit_date: pd.Timestamp | None
    entry_price: float
    exit_price: float | None
    cost: float          # cash paid in, fees included
    proceeds: float      # cash received back, fees taken off (or value now, if open)
    is_open: bool = False

    @property
    def pnl(self) -> float:
        return self.proceeds - self.cost

    @property
    def return_pct(self) -> float:
        return self.pnl / self.cost if self.cost else 0.0

    @property
    def days_held(self) -> int:
        end = self.exit_date if self.exit_date is not None else self.entry_date
        return int((end - self.entry_date).days)


@dataclass
class Result:
    strategy: str
    params: dict
    tickers: list[str]
    equity: pd.Series
    trades: list[Trade]
    orders: int
    exposure: pd.Series          # fraction of equity invested at each close
    weights: pd.DataFrame        # strategy target weights (signal dates)
    capital: float
    costs: Costs
    fees_paid: float = 0.0
    meta: dict = field(default_factory=dict)

    @property
    def closed_trades(self) -> list[Trade]:
        return [t for t in self.trades if not t.is_open]


def run_backtest(
    data: dict[str, pd.DataFrame],
    strategy: Strategy,
    capital: float = 10_000.0,
    costs: Costs | None = None,
    start=None,
    end=None,
    weights: pd.DataFrame | None = None,
) -> Result:
    """Simulate `strategy` on `data` between start and end (inclusive).

    Price history before `start` is still used to warm up indicators.
    """
    costs = costs or Costs()
    if end is not None:
        data = {t: df[df.index <= pd.Timestamp(end)] for t, df in data.items()}
    tickers = list(data)
    dates = calendar(data)
    if weights is None:
        weights = strategy.target_weights(data)
    weights = weights.reindex(index=dates, columns=tickers).fillna(0.0)

    opens = pd.DataFrame({t: df["Open"] for t, df in data.items()}).reindex(dates)
    closes = pd.DataFrame({t: df["Close"] for t, df in data.items()}).reindex(dates)
    marks = closes.ffill()

    start_ts = pd.Timestamp(start) if start is not None else dates[0]
    first = int(dates.searchsorted(start_ts))
    if first >= len(dates):
        raise ValueError("start date is after the last price")

    W = weights.to_numpy()
    O = opens.to_numpy()
    M = marks.to_numpy()
    n = len(tickers)
    slip = costs.slippage_bps / 1e4

    cash = float(capital)
    shares = np.zeros(n)
    held_w = np.zeros(n)        # target weight we last traded to
    open_trades: dict[int, Trade] = {}
    trades: list[Trade] = []
    orders = 0
    fees = 0.0
    eq = np.empty(len(dates) - first)
    expo = np.empty(len(dates) - first)

    for k, i in enumerate(range(first, len(dates))):
        day = dates[i]
        # trade today's open on the signal from the previous close
        target = W[i - 1] if i > 0 else np.zeros(n)
        change = np.where(np.abs(target - held_w) > 1e-9)[0]

        if len(change):
            px_now = np.where(np.isnan(O[i]), M[i - 1] if i > 0 else O[i], O[i])
            equity_open = cash + np.nansum(shares * px_now)
            tradable = [j for j in change if not np.isnan(O[i, j])]
            desired = {j: target[j] * equity_open / O[i, j] for j in tradable}
            # sells first
            for j in tradable:
                qty = shares[j] - desired[j]
                if qty <= 1e-12:
                    continue
                if desired[j] < 1e-9:
                    qty = shares[j]
                fill = O[i, j] * (1 - slip)
                value = qty * fill
                fee = costs.fee(value)
                cash += value - fee
                fees += fee
                orders += 1
                shares[j] -= qty
                tr = open_trades.get(j)
                if tr is not None:
                    tr.proceeds += value - fee
                    if shares[j] <= 1e-9:
                        shares[j] = 0.0
                        tr.exit_date, tr.exit_price = day, fill
                        trades.append(tr)
                        del open_trades[j]
                held_w[j] = target[j]
            # then buys
            for j in tradable:
                qty = desired[j] - shares[j]
                if qty <= 1e-12:
                    held_w[j] = target[j]
                    continue
                fill = O[i, j] * (1 + slip)
                value = qty * fill
                if value + costs.fee(value) > cash:
                    value = max(0.0, (cash - costs.commission) / (1 + costs.commission_bps / 1e4))
                    qty = value / fill
                if qty <= 1e-12:
                    continue   # cannot afford; try again tomorrow
                fee = costs.fee(value)
                cash -= value + fee
                fees += fee
                orders += 1
                shares[j] += qty
                tr = open_trades.get(j)
                if tr is None:
                    open_trades[j] = Trade(tickers[j], day, None, fill, None, value + fee, 0.0)
                else:
                    tr.cost += value + fee
                held_w[j] = target[j]

        pos_value = np.nansum(shares * M[i])
        eq[k] = cash + pos_value
        expo[k] = pos_value / eq[k] if eq[k] > 0 else 0.0

    last = dates[-1]
    for j, tr in open_trades.items():
        tr.proceeds += shares[j] * M[-1, j]
        tr.exit_date, tr.exit_price, tr.is_open = last, M[-1, j], True
        trades.append(tr)
    trades.sort(key=lambda t: t.entry_date)

    idx = dates[first:]
    return Result(
        strategy=strategy.name,
        params=dict(strategy.params),
        tickers=tickers,
        equity=pd.Series(eq, index=idx, name="equity"),
        trades=trades,
        orders=orders,
        exposure=pd.Series(expo, index=idx, name="exposure"),
        weights=weights,
        capital=float(capital),
        costs=costs,
        fees_paid=fees,
    )
