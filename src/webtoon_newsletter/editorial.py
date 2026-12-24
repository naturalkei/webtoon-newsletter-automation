from __future__ import annotations

from .models import ReviewAnalysis, ScoredWebtoon, Webtoon
from .reviews import analyze_reviews
from .scoring import trend_score


def _story_angle(item: Webtoon, reasons: list[str], review: ReviewAnalysis) -> str:
    movement = ""
    if item.rank is not None and item.previous_rank is not None:
        delta = item.previous_rank - item.rank
        if delta >= 5:
            movement = f"The {delta}-place jump is the hook: something changed this week."
        elif delta > 0:
            movement = "A steady climb suggests word of mouth rather than a one-day spike."
    theme = review.themes[0] if review.themes else "reader curiosity"
    genre = item.genre or "webtoon"
    lead = movement or f"A {genre} title readers keep returning to."
    return f"{lead} Lead with {theme}, then explain the trend signal: {reasons[0].lower()}."


def _who_should_read(item: Webtoon, review: ReviewAnalysis) -> str:
    genre = item.genre or "webtoon"
    theme = review.themes[0] if review.themes else "a fresh premise"
    return f"Readers who like {genre} stories and care most about {theme}."


def rank_webtoons(webtoons: list[Webtoon], reviews_by_id: dict[str, list]) -> list[ScoredWebtoon]:
    scored: list[ScoredWebtoon] = []
    for item in webtoons:
        trend, reasons = trend_score(item)
        review = analyze_reviews(reviews_by_id.get(item.id, []))
        sentiment_points = (review.sentiment_score + 1) / 2 * 20  # 0..20
        volume_points = min(10.0, review.review_count * 1.2)
        editorial = round(trend * 0.70 + sentiment_points + volume_points, 1)
        scored.append(
            ScoredWebtoon(
                webtoon=item,
                trend_score=trend,
                editorial_score=min(100.0, editorial),
                trend_reasons=reasons,
                review=review,
                story_angle=_story_angle(item, reasons, review),
                who_should_read=_who_should_read(item, review),
            )
        )
    return sorted(scored, key=lambda s: s.editorial_score, reverse=True)
