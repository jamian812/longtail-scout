"""CLI:  python3 -m longtail scout|check <mint-or-id>|movers [--out DIR] [--html]"""
import argparse
import json
import os
import sys

from . import agent


def main(argv=None):
    ap = argparse.ArgumentParser(prog="longtail", description="LongTail Scout — Solana long-tail agent (CoinGecko data)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scout", help="screen new Solana pools")
    s.add_argument("--pages", type=int, default=2)
    s.add_argument("--min-score", type=int, default=40)
    c = sub.add_parser("check", help="due-diligence memo for a Solana mint or CoinGecko id")
    c.add_argument("identifier")
    m = sub.add_parser("movers", help="biggest 24h movers, Solana ecosystem, mcap < $100M")
    for p in (s, c, m):
        p.add_argument("--out", default=None, help="output directory (default: stdout only)")
        p.add_argument("--html", action="store_true", help="also write an HTML demo page")
    args = ap.parse_args(argv)

    if args.cmd == "scout":
        result = agent.scout(pages=args.pages, min_score=args.min_score)
        stem = "brief_scout"
    elif args.cmd == "check":
        result = agent.check(args.identifier)
        stem = "check_" + args.identifier[:12]
    else:
        result = agent.movers()
        stem = "brief_movers"

    md = agent.to_markdown(result)
    print(md)
    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, stem + ".md"), "w") as fh:
            fh.write(md)
        with open(os.path.join(args.out, stem + ".json"), "w") as fh:
            json.dump(result, fh, indent=2, default=str)
        if args.html:
            with open(os.path.join(args.out, stem + ".html"), "w") as fh:
                fh.write(agent.to_html(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
