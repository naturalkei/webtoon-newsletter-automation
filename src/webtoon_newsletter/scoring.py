from __future__ import annotations

import math

from .models import Webtoon


def _growth(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous <= 0:
        return None
    return (current - previous) / previous


def _growth_points(rate: float | None, cap: float) -> float:
    if rate is None:
        return 0.0
    # Diminishing returns: 10% growth is meaningful, 200% should not explode.
    return max(0.0, min(cap, math.log1p(max(rate, 0.0)) / math.log(2) * cap * 0.55))


def trend_score(item: Webtoon) -> tuple[float, list[str]]:
    """Return a 0-100 trend score plus human-readable reasons."""
    score = 0.0
    reasons: list[str] = []

    if item.rank is not None:
        # Current visibility: #1 gets the full 25 points, decaying by rank.
        score += max(0.0, 25.0 - (item.rank - 1) * 1.6)
        reasons.append(f"Currently ranked #{item.rank}")
    if item.rank is not None and item.previous_rank is not None:
        movement = item.previous_rank - item.rank
        if movement > 0:
            score += min(25.0, movement * 3.5)
            reasons.append(f"Up {movement} places (from #{item.previous_rank})")
        elif movement < 0:
            score += max(-8.0, movement * 1.2)
            reasons.append(f"Down {abs(movement)} places (from #{item.previous_rank})")
        else:
            reasons.append("Rank unchanged")

    for label, current, previous, cap in (
        ("Views", item.views, item.previous_views, 20.0),
        ("Likes", item.likes, item.previous_likes, 16.0),
        ("Comments", item.comments, item.previous_comments, 14.0),
    ):
        rate = _growth(current, previous)
        if rate is not None:
            score += _growth_points(rate, cap)
            if rate >= 0.05:
                reasons.append(f"{label} up {rate:.0%} period over period")
            elif rate <= -0.05:
                reasons.append(f"{label} down {abs(rate):.0%} period over period")

    if not reasons:
        reasons.append("Limited trend signals in the supplied data")
    return round(max(0.0, min(100.0, score)), 1), reasons
