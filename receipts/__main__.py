from __future__ import annotations

import argparse
import json
import os
import sys

from .collect import MINT_RE
from .http import Http
from .report import build_report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="receipts", description="Solana token due diligence, with receipts.")
    p.add_argument("token", help="Solana mint address or CoinGecko coin id")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true", help="JSON output")
    g.add_argument("--md", action="store_true", help="Markdown output (default)")
    p.add_argument("--cache", nargs="?", const=".cache/receipts", default=os.environ.get("RECEIPTS_CACHE_DIR"),
                   help="cache upstream responses on disk (dev only)")
    a = p.parse_args(argv)
    try:
        rep = build_report(a.token, Http(cache_dir=a.cache))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(rep.to_dict(), indent=2) if a.json else rep.to_markdown())
    return 0 if rep.mint else 1


if __name__ == "__main__":
    sys.exit(main())
