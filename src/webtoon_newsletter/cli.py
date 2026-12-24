from __future__ import annotations

import argparse
import json

from .collectors import COLLECTORS, collect, rss_collect
from .pipeline import run_pipeline
from .verification import verify_mentions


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
    col.add_argument("--corroborate", help="Mentions JSON (e.g. RSS) to fact-check against")
    feeds = sub.add_parser("collect-feeds", help="Collect all RSS feeds from a config file")
    feeds.add_argument("--config", default="config/feeds.json")
    feeds.add_argument("--max", type=int, default=10, help="Max mentions per feed")
    feeds.add_argument("--out", help="Write mentions JSON here (default: stdout)")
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
        corroborating = []
        if args.corroborate:
            from pathlib import Path as _P
            try:
                other = json.loads(_P(args.corroborate).read_text(encoding="utf-8"))
                corroborating = [f"{m.get('title','')} {m.get('text','')}"
                                 for m in other.get("mentions", [])]
            except (OSError, ValueError):
                corroborating = []
        mentions = verify_mentions(mentions, corroborating)
        payload = json.dumps({"mentions": mentions}, ensure_ascii=False, indent=2)
        if args.out:
            from pathlib import Path
            Path(args.out).write_text(payload, encoding="utf-8")
            verdicts = {}
            for m in mentions:
                v = m["verification"]["verdict"]; verdicts[v] = verdicts.get(v, 0) + 1
            print(json.dumps({"platform": args.platform, "mentions": len(mentions),
                              "verdicts": verdicts, "out": args.out}))
        else:
            print(payload)
        return 0
    if args.command == "collect-feeds":
        from pathlib import Path
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        mentions = []
        for feed in config.get("feeds", []):
            try:
                found = rss_collect(feed["url"], max_results=args.max)
            except Exception as exc:  # one bad feed must not kill the run
                print(json.dumps({"feed": feed.get("name"), "error": str(exc)}))
                continue
            for m in found:
                d = m.to_dict(); d["author"] = d["author"] or feed.get("name", "")
                mentions.append(d)
        payload = json.dumps({"mentions": mentions}, ensure_ascii=False, indent=2)
        if args.out:
            Path(args.out).write_text(payload, encoding="utf-8")
            print(json.dumps({"feeds": len(config.get("feeds", [])), "mentions": len(mentions), "out": args.out}))
        else:
            print(payload)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
