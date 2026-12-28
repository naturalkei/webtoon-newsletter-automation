from __future__ import annotations

import re

from .models import Review, Webtoon


def _num(value) -> float | None:
    if value in (None, "", "-"):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    multipliers = {"k": 1_000, "m": 1_000_000, "만": 10_000, "억": 100_000_000}
    suffix = text[-1:].lower()
    try:
        if suffix in multipliers:
            return float(text[:-1]) * multipliers[suffix]
        return float(text)
    except ValueError:
        return None


def _int(value) -> int | None:
    number = _num(value)
    return int(number) if number is not None else None


def _slug(text: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]+", "-", text.lower()).strip("-")


def normalize_webtoons(records: list[dict]) -> list[Webtoon]:
    """Normalize records and dedupe by id, falling back to title+creator."""
    by_key: dict[str, Webtoon] = {}
    for record in records:
        title = str(record.get("title") or "").strip()
        if not title:
            continue
        creator = str(record.get("creator") or record.get("author") or "").strip()
        webtoon_id = str(record.get("id") or _slug(f"{title}-{creator}")).strip()
        item = Webtoon(
            id=webtoon_id,
            title=title,
            creator=creator,
            publisher=str(record.get("publisher") or "").strip(),
            platform=str(record.get("platform") or "").strip(),
            genre=str(record.get("genre") or "").strip(),
            rank=_int(record.get("rank")),
            previous_rank=_int(record.get("previous_rank")),
            views=_num(record.get("views")),
            previous_views=_num(record.get("previous_views")),
            likes=_num(record.get("likes")),
            previous_likes=_num(record.get("previous_likes")),
            comments=_num(record.get("comments")),
            previous_comments=_num(record.get("previous_comments")),
            url=str(record.get("url") or "").strip(),
            summary=str(record.get("summary") or "").strip(),
            title_ko=str(record.get("title_ko") or "").strip(),
            summary_ko=str(record.get("summary_ko") or "").strip(),
        )
        key = item.id or _slug(f"{item.title}-{item.creator}")
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = item
        else:
            # Keep the record with the better (lower) rank; fill missing fields.
            if item.rank is not None and (existing.rank is None or item.rank < existing.rank):
                for field_name in ("summary", "url", "genre", "platform"):
                    if not getattr(item, field_name):
                        setattr(item, field_name, getattr(existing, field_name))
                by_key[key] = item
    return list(by_key.values())


def normalize_reviews(records: list[dict]) -> list[Review]:
    reviews: list[Review] = []
    seen: set[tuple[str, str]] = set()
    for record in records:
        webtoon_id = str(record.get("webtoon_id") or record.get("id") or "").strip()
        text = str(record.get("text") or record.get("review") or "").strip()
        if not webtoon_id or not text:
            continue
        key = (webtoon_id, text.lower())
        if key in seen:
            continue
        seen.add(key)
        reviews.append(
            Review(
                webtoon_id=webtoon_id,
                text=text,
                rating=_num(record.get("rating")),
                date=str(record.get("date") or "").strip(),
                source=str(record.get("source") or "").strip(),
            )
        )
    return reviews
