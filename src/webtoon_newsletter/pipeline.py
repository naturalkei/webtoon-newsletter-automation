from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .adapters import FileAdapter
from .editorial import attributable_only, rank_webtoons, select_with_cooldown
from .ingest import normalize_reviews, normalize_webtoons
from .render import render_html, render_markdown

SEOUL_TZ = ZoneInfo("Asia/Seoul")


def seoul_today(now: datetime | None = None):
    """Return today's date in Asia/Seoul, regardless of the runner timezone.

    GitHub Actions runners use UTC and the daily schedule fires at 23:00 UTC
    (08:00 KST the next day), so a naive date.today() labels every issue
    with the previous day.
    """
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(SEOUL_TZ).date()


DEFAULT_CONFIG = {
    "newsletter_title": "Rising Webtoons Daily",
    "top_n": 5,
    "language": "en",
    "output_dir": "output",
    "schedule": "daily 08:00 Asia/Seoul",
    "email_provider": {
        "provider": "placeholder",
        "from_name": "",
        "from_email": "",
        "api_key_env": "NEWSLETTER_API_KEY",
        "audience_id_env": "NEWSLETTER_AUDIENCE_ID",
    },
}


def load_config(path: str | Path | None) -> dict:
    config = dict(DEFAULT_CONFIG)
    if path:
        loaded = json.loads(Path(path).read_text(encoding="utf-8"))
        config.update(loaded)
    return config


def run_pipeline(
    webtoons_path: str | Path,
    reviews_path: str | Path | None = None,
    config_path: str | Path | None = None,
    issue_date: str | None = None,
    output_dir: str | Path | None = None,
) -> dict:
    config = load_config(config_path)
    issue_date = issue_date or seoul_today().isoformat()
    out_dir = Path(output_dir or config.get("output_dir") or "output")
    out_dir.mkdir(parents=True, exist_ok=True)

    adapter = FileAdapter(webtoons_path, reviews_path)
    webtoons = attributable_only(normalize_webtoons(adapter.fetch_webtoons()))
    reviews = normalize_reviews(adapter.fetch_reviews())
    reviews_by_id: dict[str, list] = defaultdict(list)
    for review in reviews:
        reviews_by_id[review.webtoon_id].append(review)

    history_path = Path(config.get("mention_history_path") or "data/mention-history.json")
    history = {}
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            history = {}
    ranked = select_with_cooldown(
        rank_webtoons(webtoons, reviews_by_id), history,
        date.fromisoformat(issue_date), int(config.get("top_n", 5)),
        int(config.get("mention_cooldown_days", 30)),
    )
    for item in ranked:
        history[item.webtoon.id] = issue_date
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    title = str(config.get("newsletter_title") or DEFAULT_CONFIG["newsletter_title"])

    markdown = render_markdown(ranked, issue_date, title)
    html_doc = render_html(ranked, issue_date, title)
    md_path = out_dir / f"newsletter-{issue_date}.md"
    html_path = out_dir / f"newsletter-{issue_date}.html"
    md_path.write_text(markdown, encoding="utf-8")
    html_path.write_text(html_doc, encoding="utf-8")

    return {
        "date": issue_date,
        "items": len(ranked),
        "markdown": str(md_path),
        "html": str(html_path),
        "top_title": ranked[0].webtoon.title if ranked else None,
    }
