"""Source adapters.

Only use data you are authorized to use: your own exports, a platform's
official API/feed, a partner feed, or data covered by a license/permission.
This project intentionally does not scrape Naver, Kakao, or other webtoon
platforms.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Protocol


class SourceAdapter(Protocol):
    """Interface for authorized data sources.

    Implementations should return plain dictionaries matching the schema in
    README.md. Keep credentials in environment variables or a secret manager,
    never in this repository.
    """

    def fetch_webtoons(self) -> list[dict]:
        ...

    def fetch_reviews(self) -> list[dict]:
        ...


def _read_records(path: str | Path) -> list[dict]:
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            # Allow {"webtoons": [...]} / {"reviews": [...]} / {"items": [...]}
            for key in ("webtoons", "reviews", "items", "data"):
                if isinstance(data.get(key), list):
                    return data[key]
            raise ValueError(f"No record list found in {path}")
        if isinstance(data, list):
            return data
        raise ValueError(f"Expected a JSON list or object in {path}")
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    raise ValueError(f"Unsupported input format: {path.suffix} (use .json or .csv)")


class FileAdapter:
    """CSV/JSON adapter for exports, fixtures, and authorized feed dumps."""

    def __init__(self, webtoons_path: str | Path, reviews_path: str | Path | None = None):
        self.webtoons_path = webtoons_path
        self.reviews_path = reviews_path

    def fetch_webtoons(self) -> list[dict]:
        return _read_records(self.webtoons_path)

    def fetch_reviews(self) -> list[dict]:
        if not self.reviews_path:
            return []
        return _read_records(self.reviews_path)


class AuthorizedFeedAdapter:
    """Placeholder for an official API or licensed partner feed.

    To implement it:
    1. Confirm the provider's terms allow this use and redistribution in a
       newsletter.
    2. Read credentials from environment variables.
    3. Map provider fields to the schema in README.md.
    4. Cache raw responses with timestamps for auditability.
    """

    def fetch_webtoons(self) -> list[dict]:
        raise NotImplementedError("Connect an authorized official/licensed feed here.")

    def fetch_reviews(self) -> list[dict]:
        raise NotImplementedError("Connect an authorized official/licensed feed here.")
