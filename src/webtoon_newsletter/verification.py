"""Verification layer for community research (YouTube-first).

Goal: keep fake news, AI-automation spam, and engagement bait out of the
newsletter, and label what remains with an explainable trust verdict.

Process per mention:
1. Spam / scam screen      — off-platform lures, money promises, link farms
2. Clickbait / fake-news screen — sensational unverifiable claims
3. AI-automation screen    — disclosed or boilerplate mass-produced content
4. Channel credibility     — subscribers, upload volume, channel age
5. Engagement sanity       — like/view and comment/view ratios
6. Cross-source corroboration — same claim keywords in RSS headlines or
   from multiple independent channels (fact-check step)

Verdicts: verified (>=75) · likely_ok (>=55) · unverified (>=35) · flagged (<35)
Only verified/likely_ok are published on the site; everything is kept in the
JSON with reasons so a human editor can audit the filter.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone

SPAM_PATTERNS = [
    (r"텔레그램|telegram|오픈채팅|카톡|kakao\s*talk", "off-platform lure (telegram/kakao)"),
    (r"무료\s*(코인|돈|수익)|돈\s*버는|월\s*\d+\s*만원|부업|재테크\s*비법", "money-making promise"),
    (r"bit\.ly|tinyurl|t\.me/|shorturl|링크\s*클릭|프로필\s*링크", "link-farm / click lure"),
    (r"구독자\s*이벤트|경품|당첨|선착순", "giveaway bait"),
    (r"(https?://\S+\s*){3,}", "link stuffing"),
]
CLICKBAIT_PATTERNS = [
    (r"충격|소름|미쳤다|경악|발칵|난리|폭로|숨겨진\s*진실|알고\s*보니", "sensational clickbait wording"),
    (r"100\s*%|절대|무조건|확실히\s*망|공식\s*발표|속보|긴급", "absolute/unverified claim wording"),
    (r"사망|죽었다|체포|구속|은퇴\s*선언|결별", "high-impact claim needs corroboration"),
    (r"[!?]{3,}", "excessive punctuation"),
]
AI_PATTERNS = [
    (r"\bAI\b.*(자동|생성|제작)|자동\s*(생성|업로드|제작)|TTS|ai[- ]?generated|auto[- ]?generated",
     "disclosed AI/automation production"),
    (r"이\s*영상은\s*AI|AI로\s*만든|인공지능이\s*만든", "AI-made disclosure"),
]
STOPWORDS = {
    "웹툰", "추천", "리뷰", "shorts", "쇼츠", "영상", "the", "and", "for",
    "webtoon", "review", "추천해줘", "이유", "정리",
}


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[가-힣]{2,}|[a-zA-Z]{3,}", (text or "").lower())
    return {w for w in words if w not in STOPWORDS}


def _channel_age_days(metrics: dict) -> float | None:
    created = metrics.get("channel_created_at") or ""
    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).days
    except ValueError:
        return None


def verify_mention(mention: dict, corroborating_texts: list[str] | None = None,
                   channel_counts: Counter | None = None) -> dict:
    """Return {trust_score, verdict, reasons, flags} for one mention dict."""
    title = mention.get("title", "")
    text = mention.get("text", "")
    haystack = f"{title} {text}"
    metrics = mention.get("metrics") or {}
    score = 70.0
    reasons: list[str] = []
    flags: list[str] = []

    for pattern, label in SPAM_PATTERNS:
        if re.search(pattern, haystack, re.IGNORECASE):
            score -= 35; flags.append(f"spam: {label}")
    hashtags = len(re.findall(r"#\S+", haystack))
    if hashtags >= 8:
        score -= 10; flags.append(f"spam: hashtag stuffing ({hashtags})")
    emojis = len(re.findall(r"[\U0001F300-\U0001FAFF☀-➿]", haystack))
    if emojis >= 8:
        score -= 5; flags.append(f"spam: emoji stuffing ({emojis})")

    for pattern, label in CLICKBAIT_PATTERNS:
        if re.search(pattern, haystack, re.IGNORECASE):
            score -= 12; flags.append(f"clickbait: {label}")

    for pattern, label in AI_PATTERNS:
        if re.search(pattern, haystack, re.IGNORECASE):
            score -= 15; flags.append(f"ai-automation: {label}")

    # Channel credibility
    subs = metrics.get("channel_subscribers")
    videos = metrics.get("channel_video_count")
    if isinstance(subs, (int, float)):
        if subs >= 100_000:
            score += 10; reasons.append(f"established channel ({int(subs):,} subscribers)")
        elif subs >= 10_000:
            score += 5; reasons.append(f"mid-size channel ({int(subs):,} subscribers)")
        elif subs < 100:
            score -= 10; flags.append(f"tiny channel ({int(subs)} subscribers)")
    if isinstance(videos, (int, float)) and videos > 3000:
        score -= 10; flags.append(f"mass-upload pattern ({int(videos):,} videos)")
    age = _channel_age_days(metrics)
    if age is not None and age < 30:
        score -= 10; flags.append(f"brand-new channel ({int(age)} days old)")

    # Engagement sanity
    views = metrics.get("view_count")
    likes = metrics.get("like_count")
    comments = metrics.get("comment_count")
    if isinstance(views, (int, float)) and views > 0:
        if isinstance(likes, (int, float)):
            ratio = likes / views
            if ratio > 0.35:
                score -= 15; flags.append(f"suspicious like/view ratio ({ratio:.0%})")
            elif ratio >= 0.01:
                score += 5; reasons.append(f"healthy like/view ratio ({ratio:.1%})")
        if isinstance(comments, (int, float)) and comments / views > 0.2:
            score -= 10; flags.append("suspicious comment/view ratio")
        if views < 50:
            score -= 5; flags.append(f"almost no views ({int(views)})")

    # Fact-check: corroboration from independent sources
    tokens = _tokens(title)
    corroborated = 0
    for other in corroborating_texts or []:
        if len(tokens & _tokens(other)) >= 2:
            corroborated += 1
    if corroborated >= 2:
        score += 15; reasons.append(f"corroborated by {corroborated} independent sources")
    elif corroborated == 1:
        score += 8; reasons.append("corroborated by 1 independent source")
    elif any("high-impact" in f or "unverified claim" in f for f in flags):
        score -= 10; flags.append("fact-check: high-impact claim with no corroboration")

    if channel_counts is not None:
        same_channel = channel_counts.get(mention.get("author", ""), 0)
        if same_channel >= 4:
            score -= 8; flags.append(f"channel flooding this result set ({same_channel} posts)")

    score = max(0.0, min(100.0, round(score, 1)))
    verdict = ("verified" if score >= 75 else "likely_ok" if score >= 55
               else "unverified" if score >= 35 else "flagged")
    return {"trust_score": score, "verdict": verdict, "reasons": reasons, "flags": flags}


def verify_mentions(mentions: list[dict],
                    corroborating_texts: list[str] | None = None) -> list[dict]:
    """Annotate each mention with verification; corroborate across the batch too."""
    channel_counts = Counter(m.get("author", "") for m in mentions)
    batch_texts = [f"{m.get('title', '')} {m.get('text', '')}" for m in mentions]
    verified = []
    for i, mention in enumerate(mentions):
        others = [t for j, t in enumerate(batch_texts) if j != i]
        # Only count other channels as independent corroboration.
        independent = [t for j, t in enumerate(others)
                       if mentions[j if j < i else j + 1].get("author") != mention.get("author")]
        result = verify_mention(
            mention,
            corroborating_texts=(corroborating_texts or []) + independent,
            channel_counts=channel_counts,
        )
        verified.append({**mention, "verification": result})
    return verified


def publishable(mentions: list[dict]) -> list[dict]:
    """Mentions allowed on the public site (verified / likely_ok)."""
    return [m for m in mentions
            if m.get("verification", {}).get("verdict") in ("verified", "likely_ok")]
