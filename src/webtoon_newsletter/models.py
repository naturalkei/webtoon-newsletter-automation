from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Webtoon:
    id: str
    title: str
    creator: str = ""
    publisher: str = ""
    platform: str = ""
    genre: str = ""
    rank: int | None = None
    previous_rank: int | None = None
    views: float | None = None
    previous_views: float | None = None
    likes: float | None = None
    previous_likes: float | None = None
    comments: float | None = None
    previous_comments: float | None = None
    url: str = ""
    summary: str = ""
    title_ko: str = ""
    summary_ko: str = ""


@dataclass
class Review:
    webtoon_id: str
    text: str
    rating: float | None = None
    date: str = ""
    source: str = ""


@dataclass
class ReviewAnalysis:
    review_count: int = 0
    average_rating: float | None = None
    sentiment_score: float = 0.0  # -1..1
    positive_ratio: float = 0.0
    negative_ratio: float = 0.0
    keywords: list[str] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    caution_flags: list[str] = field(default_factory=list)


@dataclass
class ScoredWebtoon:
    webtoon: Webtoon
    trend_score: float
    editorial_score: float
    trend_reasons: list[str]
    review: ReviewAnalysis
    story_angle: str
    who_should_read: str
