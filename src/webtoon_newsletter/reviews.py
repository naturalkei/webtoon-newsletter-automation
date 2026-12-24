from __future__ import annotations

import re
from collections import Counter

from .models import Review, ReviewAnalysis

POSITIVE = {
    "amazing", "beautiful", "best", "binge", "brilliant", "cute", "emotional",
    "engaging", "favorite", "fun", "funny", "great", "gripping", "heartwarming",
    "hooked", "love", "loved", "masterpiece", "moving", "recommend", "stunning",
    "thrilling", "touching", "underrated", "wholesome",
    "감동", "꿀잼", "대박", "명작", "몰입", "설렘", "소름", "재밌", "재미",
    "좋아", "좋았", "추천", "최고", "힐링", "웃겼", "예쁘", "탄탄",
}
NEGATIVE = {
    "boring", "confusing", "disappointing", "dropped", "frustrating", "messy",
    "predictable", "repetitive", "slow", "toxic", "uncomfortable", "weak",
    "답답", "실망", "아쉽", "억지", "지루", "불편", "느려", "반복", "예측",
}
THEME_KEYWORDS = {
    "artwork and visual polish": {"art", "artwork", "beautiful", "drawing", "stunning", "그림", "작화", "예쁘"},
    "emotional payoff": {"emotional", "heartwarming", "moving", "touching", "감동", "힐링", "설렘"},
    "binge-worthy pacing": {"binge", "gripping", "hooked", "몰입", "꿀잼", "소름"},
    "humor and charm": {"cute", "fun", "funny", "wholesome", "웃겼", "재밌"},
    "characters readers root for": {"character", "characters", "favorite", "love", "주인공", "캐릭터"},
    "plot twists and tension": {"twist", "thrilling", "mystery", "반전", "긴장"},
    "pacing concerns": {"slow", "boring", "repetitive", "지루", "느려", "반복"},
    "story logic concerns": {"confusing", "messy", "predictable", "억지", "예측", "답답"},
}
STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "have", "has", "are", "was", "so", "to", "of", "in", "is", "it", "my", "me", "i", "a", "an", "on", "at", "by", "or", "as", "be", "very", "such",
    "were", "but", "not", "you", "your", "its", "it's", "from", "they", "them",
    "너무", "정말", "진짜", "그리고", "하지만", "에서", "으로", "이다", "있는",
}
TOKEN_RE = re.compile(r"[0-9a-zA-Z가-힣]+")


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def analyze_reviews(reviews: list[Review]) -> ReviewAnalysis:
    if not reviews:
        return ReviewAnalysis(caution_flags=["No reviews supplied; do not over-claim reader sentiment."])

    pos = neg = 0
    positive_reviews = negative_reviews = 0
    counter: Counter[str] = Counter()
    ratings = [r.rating for r in reviews if r.rating is not None]

    for review in reviews:
        tokens = _tokens(review.text)
        counter.update(t for t in tokens if len(t) >= 2 and t not in STOPWORDS)
        # Korean lexicon entries are stems, so substring matching helps.
        lowered = review.text.lower()
        p = sum(1 for word in POSITIVE if word in lowered)
        n = sum(1 for word in NEGATIVE if word in lowered)
        pos += p
        neg += n
        if p > n:
            positive_reviews += 1
        elif n > p:
            negative_reviews += 1

    total_hits = pos + neg
    sentiment = (pos - neg) / total_hits if total_hits else 0.0
    keywords = [word for word, _ in counter.most_common(8)]

    all_text = " ".join(r.text.lower() for r in reviews)
    theme_scores = []
    for theme, words in THEME_KEYWORDS.items():
        hits = sum(1 for word in words if word in all_text)
        if hits:
            theme_scores.append((hits, theme))
    themes = [theme for _, theme in sorted(theme_scores, reverse=True)[:3]]

    flags: list[str] = []
    negative_ratio = negative_reviews / len(reviews)
    positive_ratio = positive_reviews / len(reviews)
    if len(reviews) < 5:
        flags.append("Small review sample; treat sentiment as directional only.")
    if negative_ratio >= 0.35:
        flags.append("A substantial share of sampled reviews are negative; check recent chapters before recommending.")
    if positive_ratio >= 0.35 and negative_ratio >= 0.25:
        flags.append("Polarized reader response; present both sides.")
    if ratings and sum(ratings) / len(ratings) < 3.5:
        flags.append("Average supplied rating is below 3.5/5.")

    return ReviewAnalysis(
        review_count=len(reviews),
        average_rating=round(sum(ratings) / len(ratings), 2) if ratings else None,
        sentiment_score=round(sentiment, 3),
        positive_ratio=round(positive_ratio, 3),
        negative_ratio=round(negative_ratio, 3),
        keywords=keywords,
        themes=themes,
        caution_flags=flags,
    )
