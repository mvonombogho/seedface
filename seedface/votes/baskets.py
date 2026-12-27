"""Stock lists for the test. The fair ones were not picked by how they did."""

BASKETS: dict[str, dict] = {
    "sectors": {
        "about": "the 9 original US sector funds (all of the S&P 500, split by industry; none ever dropped out)",
        "fair": True,
        "tickers": "XLB XLE XLF XLI XLK XLP XLU XLV XLY".split(),
    },
    "dow2005": {
        "about": "the Dow 30 as it stood on 1 Jan 2005, winners and losers (29 of 30: old General Motors went "
                 "bankrupt in 2009 and Yahoo no longer has its prices)",
        "fair": True,
        # SBC is now T, United Technologies is now RTX
        "tickers": "AA AIG AXP BA C CAT DD DIS GE HD HON HPQ IBM INTC JNJ JPM KO MCD MMM MO MRK MSFT PFE PG RTX "
                   "T VZ WMT XOM".split(),
    },
    "spy": {"about": "SPY on its own", "fair": True, "tickers": ["SPY"]},
    "three": {
        "about": "SPY, AAPL, MSFT (Seedface's default list; AAPL and MSFT are known winners)",
        "fair": False,
        "tickers": ["SPY", "AAPL", "MSFT"],
    },
    "sp100": {
        "about": "today's S&P 100 (Sept 2026 members, so already known to have done well)",
        "fair": False,
        # GOOG left out: same company as GOOGL
        "tickers": "AAPL ABBV ABT ACN ADBE AMAT AMD AMGN AMT AMZN ANET AVGO AXP BA BAC BKNG BLK BMY BNY BRK-B C CAT "
                   "CMCSA COF COP COST CRM CSCO CVS CVX DE DELL DHR DIS DUK EMR FDX GD GE GEV GILD GM GOOGL GS HD "
                   "IBM INTC INTU ISRG JNJ JPM KO LIN LLY LMT LOW LRCX MA MCD MDLZ MDT META MMM MO MRK MS MSFT MU "
                   "NEE NFLX NOW NVDA ORCL PANW PEP PFE PG PLTR PM QCOM RTX SBUX SCHW SNDK SO T TMO TMUS TSLA TXN "
                   "UBER UNH UNP UPS USB V VZ WFC WMT XOM".split(),
    },
}
