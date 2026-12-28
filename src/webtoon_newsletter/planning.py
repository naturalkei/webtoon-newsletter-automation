"""Post planning from collected trend mentions (webtoon + webnovel)."""
from __future__ import annotations

NOVEL_WORDS = ("웹소설", "webnovel", "web novel", "소설", "연재", "회차", "작가님")


def is_webnovel_mention(mention: dict) -> bool:
    text = f"{mention.get('title', '')} {mention.get('summary', '')} {mention.get('text', '')}".lower()
    return any(w in text for w in NOVEL_WORDS)


def split_mentions(mentions):
    novel = [m for m in mentions if is_webnovel_mention(m)]
    toon = [m for m in mentions if m not in novel]
    return toon, novel


def build_post_plan(report: dict, lang: str = "ko", limit: int = 3) -> list[dict]:
    """Turn the day's dominant threads into concrete post plans.

    Each plan: working title, angle, target reader, outline, source titles.
    Plans are proposals for a human editor, never auto-published.
    """
    plans = []
    for theme in report.get("themes", [])[:limit]:
        name, count = theme["name"], theme["count"]
        titles = theme.get("titles", [])
        if lang == "ko":
            plans.append({
                "title": f"오늘의 흐름: {name} — 수집 {count}건에서 읽은 신호",
                "angle": f"'{name}' 관련 수집이 {count}건으로 가장 두드러집니다. "
                         "무슨 일이 있었는지보다 왜 지금 몰리는지를 설명하는 글이 됩니다.",
                "audience": "웹툰·웹소설 업계 흐름을 빠르게 파악하려는 독자",
                "outline": ["무슨 일이 있었나 (출처 링크와 함께)",
                            "왜 지금인가 — 반복 등장 키워드 분석",
                            "독자 반응과 주의할 점 (검증 점수 낮은 항목 제외)",
                            "다음에 지켜볼 신호"],
                "sources": titles,
            })
        else:
            plans.append({
                "title": f"Today's thread: {name} — signals from {count} collected items",
                "angle": f"'{name}' dominates today's collection with {count} items. "
                         "Explain why it is clustering now, not just what happened.",
                "audience": "Readers who want the webtoon/webnovel industry picture fast",
                "outline": ["What happened (with source links)",
                            "Why now — recurring keyword analysis",
                            "Reader reaction and cautions (low-trust items excluded)",
                            "Signals to watch next"],
                "sources": titles,
            })
    return plans
