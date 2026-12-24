from __future__ import annotations

import argparse
import json

from .collectors import COLLECTORS, collect
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="webtoon-newsletter")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Generate a dated newsletter from CSV/JSON inputs")
    run.add_argument("--input", required=True, help="Webtoon records (.json or .csv)")
    run.add_argument("--reviews", help="Review records (.json or .csv)")
    run.add_argument("--config", help="Optional config JSON")
    run.add_argument("--date", help="Issue date, YYYY-MM-DD (default: today)")
    run.add_argument("--out-dir", help="Output directory")
    col = sub.add_parser("collect", help="Collect community mentions via official APIs/feeds")
    col.add_argument("--platform", required=True, choices=sorted(COLLECTORS))
    col.add_argument("--query", required=True, help="Search query, hashtag, or RSS feed URL")
    col.add_argument("--max", type=int, default=30, help="Max mentions to collect")
    col.add_argument("--out", help="Write mentions JSON here (default: stdout)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        result = run_pipeline(
            webtoons_path=args.input,
            reviews_path=args.reviews,
            config_path=args.config,
            issue_date=args.date,
            output_dir=args.out_dir,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "collect":
        mentions = [m.to_dict() for m in collect(args.platform, args.query, args.max)]
        payload = json.dumps({"mentions": mentions}, ensure_ascii=False, indent=2)
        if args.out:
            from pathlib import Path
            Path(args.out).write_text(payload, encoding="utf-8")
            print(json.dumps({"platform": args.platform, "mentions": len(mentions), "out": args.out}))
        else:
            print(payload)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
