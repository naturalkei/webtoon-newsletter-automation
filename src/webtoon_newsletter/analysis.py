"""Commercial-grade trend analysis over collected mentions.

Turns raw mentions into an evidence-graded market brief: entity tracking
(companies/platforms), genre demand signals, theme signal strength with
cross-source corroboration, implications, risks, and a watchlist.
Every number is derived from the collected items; nothing is invented.
"""
from __future__ import annotations

from collections import Counter

ENTITIES = {
    "네이버웹툰": ["네이버웹툰", "naver webtoon", "webtoon entertainment"],
    "카카오페이지": ["카카오페이지", "kakao page"],
    "카카오엔터": ["카카오엔터", "kakao entertainment"],
    "픽코마": ["픽코마", "piccoma"],
    "리디": ["리디", "ridi"],
    "문피아": ["문피아", "munpia"],
    "조아라": ["조아라", "joara"],
    "레진": ["레진", "lezhin"],
    "탑툰": ["탑툰", "toptoon"],
    "봄툰": ["봄툰", "bomtoon"],
    "크런치롤": ["크런치롤", "crunchyroll"],
    "넷플릭스": ["넷플릭스", "netflix"],
    "디즈니": ["디즈니", "disney"],
}
GENRES = {
    "로맨스판타지": ["로판", "로맨스판타지", "계약결혼", "빙의", "회귀"],
    "무협": ["무협", "문파", "사숙", "검객"],
    "헌터·게이트": ["헌터", "게이트", "각성", "던전"],
    "학원·청춘": ["학원", "학교", "청춘"],
    "미스터리·공포": ["미스터리", "공포", "스릴러", "괴담"],
    "액션": ["액션", "배틀", "복수"],
    "일상·힐링": ["일상", "힐링", "카페", "베이커리"],
    "BL·GL": ["bl", "gl", "비엘"],
}
IMPLICATIONS = {
    "플랫폼·사업 재편": "플랫폼 구조 변화는 작가·CP 계약 조건과 유통 수수료에 직접 영향을 줍니다. "
                         "관련 공시와 계약 공지를 우선 확인하세요.",
    "IP·애니메이션 확장": "IP 확장 신호는 원작 가치 재평가로 이어집니다. 영상화 권리 보유 주체와 "
                           "원작 플랫폼을 함께 추적하세요.",
    "불법 유통·저작권": "불법 유통 이슈는 정식 유통 매출 방어와 직결됩니다. 단속 범위와 "
                         "해외 사이트 차단 동향을 지켜보세요.",
    "작품 추천·순위": "추천 콘텐츠의 반복 노출은 독자 수요의 선행 지표입니다. 같은 작품이 "
                       "여러 채널에서 반복되는지 확인하세요.",
    "AI 기술": "AI 제작·번역 도입은 제작비와 현지화 속도를 바꿉니다. 품질 논란과 함께 "
               "독자 수용도를 측정하세요.",
}


def _text(item):
    return f"{item.get('title','')} {item.get('summary','')} {item.get('text','')}".lower()


def _trust(item):
    v = item.get("verification") or {}
    return float(v.get("trust_score") or 0)


def evidence_grade(item, corroborated: bool) -> str:
    """A: trusted + corroborated + substantive body. C: thin or unverified."""
    score = _trust(item)
    body = len(item.get("summary", "")) + len(item.get("text", ""))
    points = (2 if score >= 75 else 1 if score >= 55 else 0) \
        + (1 if corroborated else 0) + (1 if body >= 300 else 0) \
        + (1 if item.get("platform") == "rss" else 0)
    return "A" if points >= 4 else "B" if points >= 2 else "C"


def analyze(items, themes, lang="ko"):
    # Dedupe by id/url/title so the same item collected via two queries
    # cannot inflate every share on the page.
    seen, unique = set(), []
    for i in items:
        key = i.get("id") or i.get("url") or i.get("title", "")
        if key and key in seen:
            continue
        seen.add(key); unique.append(i)
    items = unique
    total = len(items) or 1
    sources = Counter(i.get("image_credit") or i.get("author", "") for i in items)
    platforms = Counter(i.get("platform", "") for i in items)
    entity_counts = []
    for name, words in ENTITIES.items():
        hits = [i for i in items if any(w in _text(i) for w in words)]
        if hits:
            entity_counts.append({"name": name, "count": len(hits),
                                  "share": round(len(hits) / total * 100, 1),
                                  "platforms": sorted({i.get("platform", "") for i in hits})})
    entity_counts.sort(key=lambda e: -e["count"])
    genre_counts = []
    for name, words in GENRES.items():
        hits = sum(1 for i in items if any(w in _text(i) for w in words))
        if hits:
            genre_counts.append({"name": name, "count": hits,
                                 "share": round(hits / total * 100, 1)})
    genre_counts.sort(key=lambda g: -g["count"])

    theme_signals = []
    for theme in themes:
        ids = set(theme.get("ids") or [])
        matched = [i for i in items if i.get("id") in ids] if ids else \
            [i for i in items if i.get("title") in theme.get("titles", [])]
        if not matched:
            continue  # theme belongs to another tab's collection
        count = len(matched)
        uniq_sources = len({i.get("image_credit") or i.get("author", "") for i in matched})
        avg_trust = round(sum(_trust(i) for i in matched) / len(matched), 1) if matched else 0
        strength = round(min(100, count / total * 160 + uniq_sources * 6
                             + (avg_trust / 100) * 20), 1)
        theme_signals.append({
            "name": theme["name"], "count": count,
            "share": round(count / total * 100, 1),
            "sources": uniq_sources, "avg_trust": avg_trust,
            "strength": strength,
            "implication": IMPLICATIONS.get(theme["name"], ""),
        })

    corroborated_titles = set()
    title_tokens = []
    for i in items:
        toks = {t for t in i.get("title", "").lower().split() if len(t) > 2}
        title_tokens.append((i.get("title", ""), toks))
    for idx, (title, toks) in enumerate(title_tokens):
        for jdx, (other, otoks) in enumerate(title_tokens):
            if idx != jdx and len(toks & otoks) >= 3:
                corroborated_titles.add(title)
    grades = Counter(evidence_grade(i, i.get("title", "") in corroborated_titles)
                     for i in items)

    theme_signals.sort(key=lambda t: -t["strength"])
    brief = []
    if theme_signals:
        top = theme_signals[0]
        brief.append(f"가장 강한 신호는 '{top['name']}'로 수집의 {top['share']}%({top['count']}건), "
                     f"신호 강도 {top['strength']}/100입니다.")
    if entity_counts:
        top_e = entity_counts[0]
        brief.append(f"가장 많이 언급된 주체는 {top_e['name']}({top_e['count']}건, {top_e['share']}%)이며 "
                     f"{'·'.join(top_e['platforms'])}에서 확인됩니다.")
    if genre_counts:
        top_g = genre_counts[0]
        brief.append(f"장르 수요 신호는 {top_g['name']}이 {top_g['count']}건으로 앞섭니다.")
    brief.append(f"근거 등급 분포는 A {grades.get('A',0)}건 · B {grades.get('B',0)}건 · "
                 f"C {grades.get('C',0)}건이며, 출처는 {len(sources)}곳으로 분산돼 있습니다.")

    watchlist = [f"{e['name']} 관련 후속 공지·계약 변화" for e in entity_counts[:3]]
    watchlist += [f"'{t['name']}' 흐름의 내일 수집량 변화" for t in theme_signals[:2]]
    risks = []
    if grades.get("C", 0) > total * 0.4:
        risks.append("근거 등급 C 비중이 높아 단독 인용은 피하고 교차 확인이 필요합니다.")
    if len(sources) <= 3:
        risks.append("출처가 소수에 집중돼 있어 편향 가능성이 있습니다.")
    if not risks:
        risks.append("특이 위험 신호는 없으나, 수집 표본이 하루 단위라 추세 확정에는 "
                     "최소 7일 누적 비교가 필요합니다.")
    return {
        "total": len(items), "platforms": dict(platforms),
        "source_count": len(sources), "top_sources": sources.most_common(5),
        "entities": entity_counts, "genres": genre_counts,
        "theme_signals": theme_signals, "grades": dict(grades),
        "brief": brief, "watchlist": watchlist, "risks": risks,
    }
