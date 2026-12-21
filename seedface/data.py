"""Daily price loading with a local parquet cache.

Prices come from Yahoo Finance through yfinance, adjusted for splits and
dividends (auto_adjust=True), so Open/High/Low/Close are all on the same
adjusted scale. Each ticker is cached in .cache/prices/<TICKER>.parquet and
only refetched when the cache is older than the last weekday.

Note on survivorship bias: Yahoo only serves tickers that still trade today.
Testing on today's well-known names (AAPL, MSFT, ...) quietly skips the
companies that went bust or were delisted, which makes results look better
than a real trader would have seen. Reports repeat this warning.
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pandas as pd

COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
DEFAULT_CACHE = Path(os.environ.get("SEEDFACE_CACHE", ".cache/prices"))


def _last_weekday(today: dt.date | None = None) -> dt.date:
    today = today or dt.date.today()
    d = today - dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def drop_unfinished_bar(df: pd.DataFrame, now_ny: dt.datetime | None = None) -> pd.DataFrame:
    """Yahoo includes today's bar while the market is still open. Drop it until
    about 4:30 PM New York so a mid-day run never treats a moving price as a close."""
    from zoneinfo import ZoneInfo

    now_ny = now_ny or dt.datetime.now(ZoneInfo("America/New_York"))
    if len(df) and df.index[-1].date() == now_ny.date() and (now_ny.hour, now_ny.minute) < (16, 30):
        return df.iloc[:-1]
    return df


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[[c for c in COLUMNS if c in df.columns]].copy()
    idx = pd.to_datetime(df.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    df.index = idx.normalize()
    df.index.name = "Date"
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df.dropna(subset=["Open", "Close"])
    df = df[(df["Open"] > 0) & (df["Close"] > 0)]
    return df.astype(float)


def fetch_yahoo(ticker: str, start: str = "1990-01-01") -> pd.DataFrame:
    """Download adjusted daily bars from Yahoo Finance."""
    import yfinance as yf

    raw = yf.Ticker(ticker).history(start=start, auto_adjust=True, actions=False)
    if raw is None or raw.empty:
        raise ValueError(f"No price data returned for {ticker!r}")
    return _clean(raw)


def load_prices(
    ticker: str,
    start: str | None = None,
    end: str | None = None,
    cache_dir: Path | str | None = None,
    refresh: bool = False,
    fetcher=fetch_yahoo,
) -> pd.DataFrame:
    """Return daily OHLCV for one ticker, using the parquet cache when fresh."""
    ticker = ticker.upper().strip()
    cache_dir = Path(cache_dir or DEFAULT_CACHE)
    path = cache_dir / f"{ticker.replace('^', '_')}.parquet"

    df = None
    if path.exists() and not refresh:
        df = pd.read_parquet(path)
        stale = df.empty or df.index.max().date() < _last_weekday()
        too_short = start is not None and df.index.min() > pd.Timestamp(start) + pd.Timedelta(days=7)
        if stale or too_short:
            df = None
    if df is None:
        df = fetcher(ticker, start="1990-01-01")
        cache_dir.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path)

    df = drop_unfinished_bar(df)
    if start:
        df = df[df.index >= pd.Timestamp(start)]
    if end:
        df = df[df.index <= pd.Timestamp(end)]
    if df.empty:
        raise ValueError(f"No data for {ticker} in the requested dates")
    return df


def load_many(tickers, start=None, end=None, **kw) -> dict[str, pd.DataFrame]:
    return {t.upper(): load_prices(t, start=start, end=end, **kw) for t in tickers}
