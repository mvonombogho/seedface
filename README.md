# Seedface

A trading agent for NYSE stocks. Phase 1 is a backtester on daily bars plus a
daily signal scan that runs on GitHub Actions and posts to Telegram, so your
computer can stay off.

Seedface is advisory only. It never places trades.

## What it does

- **Prices**: daily bars from Yahoo Finance (via `yfinance`), adjusted for
  splits and dividends, cached in `.cache/prices/` so repeat runs are fast.
- **Engine**: your own small pandas engine. A signal at today's close trades
  at the **next day's open**, with commission and slippage taken off. No
  look-ahead.
- **Strategies**: one file each in `seedface/strategies/`:

  | Name | Rule |
  |---|---|
  | `buy_hold` | Buy on day one, hold. The baseline everything must beat. |
  | `ma_cross` | Hold while the 50-day average is above the 200-day average. |
  | `rsi_bounce` | Buy when RSI(14) < 30 while price is above its 200-day average; sell when RSI > 55 or price drops below the 200-day average. |
  | `breakout` | Buy a close above the 20-day high; sell a close below the 10-day low. |
  | `momentum_top3` | Each month, hold the 3 tickers with the best 6-month return (one third each). Give it 4+ tickers. |

  With several tickers, signal strategies give each ticker an equal slice
  of the account.
- **Walk-forward**: tunes settings on 5 older years, tests on the next unseen
  year, rolls forward, and stitches only the unseen years together.
- **Reports**: win rate, max drawdown, Sharpe, CAGR, trades, profit factor,
  time invested, fees, a "deflated Sharpe" luck check, and a comparison with
  buy-and-hold. Saved in `reports/<date>_<strategy>_<tickers>/` as
  `report.md`, `equity.png`, `trades.csv`, `equity.csv`, `summary.json`.

## Run it on your computer

Needs Python 3.11 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -e ".[dev]"

seedface list                                   # see the strategies
seedface run rsi_bounce AAPL MSFT               # one backtest
seedface run ma_cross SPY --param fast=20 --param slow=100 --start 2010-01-01
seedface run momentum_top3 SPY QQQ AAPL MSFT NVDA AMZN JPM XOM
seedface walkforward breakout SPY QQQ           # tune old years, test new ones
seedface compare SPY AAPL MSFT --walkforward    # all five strategies side by side
seedface scan                                   # today's signals for the watchlist
pytest                                          # engine tests
```

Useful options: `--start`, `--end`, `--capital`, `--commission`,
`--slippage-bps`, `--refresh` (redownload prices), `--no-report`.
Defaults live in `seedface.toml`.

## Run it on GitHub (computer off)

- **Backtest**: Actions tab > **backtest** > Run workflow. Left as it is, it
  compares all five strategies on SPY, AAPL and MSFT (with walk-forward).
  Pick `run` or `walkforward` to test one strategy, and change the tickers as
  you like. The summary shows on the run page and the full report is attached
  as `seedface-reports`.
- **Daily scan**: the **daily scan** workflow runs Monday to Friday at
  22:30 UTC (5:30 PM New York in winter, 1:30 AM Nairobi). It checks the
  watchlist in `seedface.toml` and sends BUY / SELL signals for the next open
  to Telegram. It skips holidays. You can also run it by hand from the
  Actions tab.
- Actions use: about 1 minute per scan plus 2 to 4 minutes per backtest
  run. Public repos run on GitHub's standard runners for free. A private repo
  shares the account's 2,000 free minutes a month with your other repos.

### Telegram setup (one time)

1. In Telegram, open **@BotFather**, send `/newbot`, pick a name and a
   username ending in `bot`. BotFather replies with a token. Keep it secret.
2. Open your new bot and send it any message (for example `hi`).
3. In a browser, open `https://api.telegram.org/bot<TOKEN>/getUpdates`
   (put your token in place of `<TOKEN>`). Find `"chat":{"id":123456789`.
   That number is your chat id.
4. On GitHub: repo **Settings > Secrets and variables > Actions > New
   repository secret**. Add `TELEGRAM_BOT_TOKEN` (the token) and
   `TELEGRAM_CHAT_ID` (the number).
5. Actions tab > **daily scan** > Run workflow to send a test message.

Until both secrets exist, the scan still runs and prints its result in the
Actions log, but sends nothing.

## Web app (phone screen)

`web/` holds a private Next.js app for Vercel's free plan: results with
charts, a Run button that starts the backtest workflow, today's signals with
entry, stop and target, and a password login. The workflows publish their
results as JSON to the `seedface-data` branch, and the app reads them from
there. Setup steps are in [web/README.md](web/README.md).

Each BUY in the scan (Telegram and web) now carries a stop at 2 x ATR(14)
below the last close, a target at twice that distance above, and a share
count sized so a stop-out loses 1% of the account. Change `stop_atr`,
`target_r` and `risk_pct` under `[scan]` in `seedface.toml`.

## Add your own strategy

Copy a file in `seedface/strategies/` (for example `breakout.py`), rename it,
change `name`, `description` and the rule in `signal()`. It appears in
`seedface list` straight away. Keep `param_grid` small: every extra setting
tried makes a lucky result more likely, and the deflated Sharpe in the report
accounts for that.

## Things to know before trusting a result

- **Survivorship bias**: Yahoo only lists stocks that still trade, so
  backtests on today's big names skip the companies that failed. Results look
  better than reality. Long-lived names and ETFs (SPY, QQQ) suffer least.
- **Fills**: fractional shares, fills at the open plus slippage. Real fills
  on gaps can be worse.
- **Costs**: default $1 per order and 5 bps slippage. Set them to what your
  broker really charges in `seedface.toml`.
- A backtest that beats buy-and-hold before costs often loses after them.
  Always compare with the `buy_hold` column.

## Planned next (phase 2)

The code is laid out so these slot in without rewriting the engine:

- Market filter (only buy when SPY is above its 200-day average, VIX check)
- Volume confirmation and skipping trades around earnings dates
- News sentiment
- A log comparing live alerts with what the backtest expected
- Intraday bars and TradingView alerts

## 127 tiny traders that vote

`seedface/votes/` holds 127 one-rule traders (momentum, breakouts, moving
averages, RSI, MACD, volume and so on). Every day each says "own it" or not,
and a stock is owned while more than half say own. The idea comes from an
Instagram post by msbintel that showed part of its rule list; the exact
definitions, 47 of the rules and SPY in place of Bitcoin are ours (see
`seedface/votes/rules.py`).

```bash
python -m seedface.votes rules             # the 127 rules
python -m seedface.votes today AAPL MSFT   # today's count (advice only)
python -m seedface.votes study dow2005     # test it on unseen years against holding SPY
```

It is also a normal strategy: `seedface run tiny_votes SPY AAPL MSFT`. The
study learns on 2000-2004, counts only 2005 onwards, and tests the plain vote
and each improvement separately. "Actions > votes study" runs it on GitHub.
