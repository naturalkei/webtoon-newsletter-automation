"""Read collected mentions and produce a summarized daily report.

Extractive, transparent summarization (no LLM dependency): sentences are
scored by keyword frequency and position, themes come from repeated terms,
and every claim links back to its source. Video items summarize the
description + top comments; RSS items summarize the feed text plus, when
reachable, the article body fetched from the original link.
"""
from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser

STOP = set("the a an and or of to in on for with is are was were be by at from as it its this that "
            "웹툰 뉴스 기사 에서 으로 하는 있는 있다 한다 된다 대한 통해 이번 지난 오늘 내일 관련 "
            "shorts 추천 영상 채널 구독 좋아요 댓글".split())
TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+-]{1,}|[가-힣]{2,}")


def keywords(texts, limit=12):
    counts = Counter()
    for text in texts:
        for tok in TOKEN.findall(text or ""):
            low = tok.lower()
            if low not in STOP and len(low) > 1:
                counts[low] += 1
    return [w for w, c in counts.most_common(limit) if c > 1] or [w for w, _ in counts.most_common(limit)]


def sentences(text):
    text = re.sub(r"\s+", " ", html.unescape(text or "")).strip()
    parts = re.split(r"(?<=[.!?。…])\s+|(?<=다\.)\s+|\n+", text)
    return [p.strip(" -·") for p in parts if len(p.strip()) >= 15]


def summarize(text, title="", max_sentences=2, max_chars=280):
    sents = sentences(text)
    if not sents:
        return ""
    freq = Counter(t.lower() for t in TOKEN.findall(text))
    title_tokens = {t.lower() for t in TOKEN.findall(title)}
    scored = []
    for i, sent in enumerate(sents):
        toks = [t.lower() for t in TOKEN.findall(sent)]
        score = sum(freq[t] for t in set(toks)) / (len(set(toks)) or 1)
        score += 2.0 * len(title_tokens & set(toks))
        score += max(0.0, 1.5 - i * 0.3)  # lead bias
        if len(sent) > 220:
            score *= 0.6
        scored.append((score, i, sent))
    picked = sorted(sorted(scored, reverse=True)[:max_sentences], key=lambda x: x[1])
    out = " ".join(s for _, _, s in picked)
    return out[:max_chars].rstrip() + ("…" if len(out) > max_chars else "")


class _Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paras, self._cur, self._skip = [], None, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer", "header"):
            self._skip += 1
        elif tag == "p" and not self._skip:
            self._cur = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "header") and self._skip:
            self._skip -= 1
        elif tag == "p" and self._cur is not None:
            text = " ".join("".join(self._cur).split())
            if len(text) >= 60:
                self.paras.append(text)
            self._cur = None

    def handle_data(self, data):
        if self._cur is not None and not self._skip:
            self._cur.append(data)


def fetch_article(url, opener=None, timeout=6, max_chars=6000):
    """Best-effort (body text, og:image) from the original link."""
    text, image = _fetch_article(url, opener, timeout, max_chars)
    return text, image


def fetch_article_text(url, opener=None, timeout=6, max_chars=6000):
    return _fetch_article(url, opener, timeout, max_chars)[0]


def _fetch_article(url, opener=None, timeout=6, max_chars=6000):
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    if "url" in query:  # Bing News apiclick wrapper
        url = query["url"][0]
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (webtoon-newsletter research)"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=timeout) as resp:
            raw = resp.read(800_000).decode("utf-8", "ignore")
    except Exception:
        return "", ""
    image = ""
    match = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', raw) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', raw)
    if match:
        image = html.unescape(match.group(1))
    parser = _Paragraphs()
    try:
        parser.feed(raw)
    except Exception:
        return "", image
    return " ".join(parser.paras)[:max_chars], image


THEMES = {
    "IP·애니메이션 확장": ["ip", "애니메이션", "드라마", "영화", "게임", "확장", "animation", "adaptation"],
    "플랫폼·사업 재편": ["카카오", "네이버", "픽코마", "인수", "분할", "매출", "ipo", "kakao", "naver", "webtoon entertainment"],
    "불법 유통·저작권": ["불법", "저작권", "단속", "piracy", "copyright", "crackdown"],
    "작품 추천·순위": ["추천", "순위", "top", "인기", "로판", "계약결혼", "ranking"],
    "AI 기술": ["ai", "인공지능", "생성형"],
}


def build_report(mentions, lang="ko", fetch_articles=True):
    """Return {overview, themes:[{name,count,items}], items:[mention+summary]}"""
    items = []
    for m in mentions:
        body = m.get("text", "")
        comments = m.get("comments") or []
        if comments:
            body = (body + " " + " ".join(comments)).strip()
        image_url = m.get("image_url", "")
        if fetch_articles and m.get("platform") == "rss" and (len(body) < 300 or not image_url):
            article, og_image = fetch_article(m.get("url", ""))
            if article:
                body = (body + " " + article).strip()
            if og_image and not image_url:
                image_url = og_image
        summary = summarize(body, m.get("title", "")) or summarize(m.get("title", ""))
        items.append({**m, "summary": summary, "body_chars": len(body), "image_url": image_url})
    texts = [f"{i.get('title','')} {i.get('summary','')}" for i in items]
    keys = keywords(texts)
    themes = []
    for name, words in THEMES.items():
        matched = [i for i in items if any(w in (i.get("title","") + " " + i.get("summary","")).lower() for w in words)]
        if matched:
            themes.append({"name": name, "count": len(matched),
                           "titles": [i["title"] for i in matched[:3]], "ids": [i.get("id") for i in matched]})
    themes.sort(key=lambda t: -t["count"])
    yt = sum(1 for i in items if i.get("platform") == "youtube")
    rss = sum(1 for i in items if i.get("platform") == "rss")
    if lang == "ko":
        overview = (f"오늘 수집한 {len(items)}건(유튜브 쇼츠 {yt}건, RSS {rss}건)을 읽고 요약했습니다. "
                    f"반복 등장한 핵심어는 {', '.join(keys[:6])}이며, "
                    + (f"가장 두드러진 흐름은 '{themes[0]['name']}'({themes[0]['count']}건)입니다." if themes else "특정 주제에 쏠리지 않았습니다."))
    else:
        overview = (f"Read and summarized {len(items)} collected items ({yt} YouTube Shorts, {rss} RSS). "
                    f"Recurring keywords: {', '.join(keys[:6])}. "
                    + (f"The dominant thread is '{themes[0]['name']}' ({themes[0]['count']} items)." if themes else "No single theme dominates."))
    return {"overview": overview, "keywords": keys, "themes": themes, "items": items}


def report_markdown(report, date, lang="ko"):
    lines = [f"# {'오늘의 웹툰 리포트' if lang=='ko' else 'Daily Webtoon Report'} · {date}", "",
             report["overview"], ""]
    if report["themes"]:
        lines.append("## " + ("주요 흐름" if lang == "ko" else "Key threads"))
        for t in report["themes"]:
            lines.append(f"- **{t['name']}** ({t['count']}): " + " / ".join(t["titles"]))
        lines.append("")
    lines.append("## " + ("항목별 요약" if lang == "ko" else "Item summaries"))
    for i in report["items"]:
        credit = i.get("image_credit") or i.get("author", "")
        lines.append(f"### [{i.get('title','')}]({i.get('url','')})")
        if i.get("summary"):
            lines.append(i["summary"])
        lines.append(f"_{'출처' if lang=='ko' else 'Source'}: {credit}_")
        lines.append("")
    return "\n".join(lines)
