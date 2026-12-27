"""python -m seedface.votes rules | today TICKERS | study [LISTS]"""

import argparse

from ..config import load_config
from .baskets import BASKETS
from .rules import RULES


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seedface.votes", description="127 one-rule traders that vote daily.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rules", help="list the 127 rules")
    p = sub.add_parser("today", help="show the latest vote for some tickers (advice only)")
    p.add_argument("tickers", nargs="+")
    p = sub.add_parser("study", help="test the vote on unseen years against holding SPY")
    p.add_argument("lists", nargs="*", metavar="LIST", help=f"any of: {', '.join(BASKETS)} (default: all)")
    p.add_argument("--out", default="reports")
    args = ap.parse_args(argv)

    if args.cmd == "rules":
        for r in RULES:
            print(f"{r.family:<16}{r.label}{'   (added by us)' if r.added else ''}")
        return
    from . import study

    if args.cmd == "today":
        study.today(args.tickers)
        return
    unknown = set(args.lists) - set(BASKETS)
    if unknown:
        ap.error(f"unknown list {', '.join(sorted(unknown))}")
    b = load_config()["backtest"]
    study.main(args.lists or list(BASKETS), float(b["capital"]), float(b["commission"]), float(b["slippage_bps"]), args.out)


if __name__ == "__main__":
    main()
