#!/usr/bin/env python3
"""Build the GitHub Pages site from the newsletter pipeline output.

Runs the same collect -> score -> analyze -> rank pipeline as the newsletter,
then renders a static site into _site/ for actions/deploy-pages.
Sample data is fictional and labeled as such on every page.
"""
from __future__ import annotations

import html
import shutil
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from webtoon_newsletter.adapters import FileAdapter  # noqa: E402
from webtoon_newsletter.editorial import rank_webtoons  # noqa: E402
from webtoon_newsletter.ingest import normalize_reviews, normalize_webtoons  # noqa: E402
from webtoon_newsletter.pipeline import load_config  # noqa: E402
from webtoon_newsletter.render import render_html, render_markdown  # noqa: E402

REPO_URL = "https://github.com/naturalkei/webtoon-newsletter-automation"
MEDIUM_URL = (
    "https://medium.nkcroft.com/"
    "i-didnt-just-find-another-chatbot-i-found-an-ai-i-can-actually-delegate-to-1468d4ab402f"
)

CSS = """
:root{--bg:#0b1020;--card:#151b31;--ink:#eef1ff;--muted:#a7b0d0;--accent:#ff7a59;--accent2:#ffd166;--line:#263056}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,'Segoe UI',Roboto,'Noto Sans KR',sans-serif;background:var(--bg);color:var(--ink);line-height:1.65}
a{color:var(--accent2)}header{padding:64px 20px 32px;text-align:center;background:radial-gradient(900px 420px at 50% -80px,#2b3a7a,transparent)}
header .kicker{letter-spacing:.18em;text-transform:uppercase;color:var(--accent);font-size:.8rem;font-weight:700}
header h1{font-size:clamp(2rem,5vw,3.4rem);margin:.2em 0}header p{color:var(--muted);max-width:680px;margin:0 auto}
main{max-width:920px;margin:0 auto;padding:24px 20px 72px}
.note{border:1px solid var(--line);background:#101731;border-radius:14px;padding:14px 18px;color:var(--muted);font-size:.95rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px;margin:20px 0}
.card h2{margin:0 0 4px;font-size:1.5rem}.rank{color:var(--accent);font-weight:800}
.meta{color:var(--muted);font-size:.92rem}.scores{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}
.score{background:#0e1430;border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:.88rem}
.score b{color:var(--accent2)}h3{margin:18px 0 4px;font-size:1rem;color:var(--accent2)}
.chips span{display:inline-block;background:#0e1430;border:1px solid var(--line);border-radius:999px;padding:2px 10px;margin:2px;font-size:.85rem;color:var(--muted)}
.warn{color:#ffb4a2}.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:20px 0}
.step{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}.step b{display:block;color:var(--accent)}
footer{text-align:center;color:var(--muted);padding:32px 20px;border-top:1px solid var(--line);font-size:.92rem}
.lang{text-align:center;padding:18px 0 0}.lang a{margin:0 8px;text-decoration:none;font-weight:700}.lang a[aria-current]{color:var(--accent);text-decoration:underline}
img.workflow{width:100%;border-radius:18px;border:1px solid var(--line);margin:20px 0}
.btn{display:inline-block;background:var(--accent);color:#fff!important;text-decoration:none;font-weight:700;border-radius:999px;padding:10px 20px;margin:6px}
.btn.ghost{background:transparent;border:1px solid var(--line);color:var(--ink)!important}
"""



# --- i18n: English is the default (root), Korean lives under /ko/ ---
STRINGS = {
    "en": {
        "lang": "en", "kicker": "Daily webtoon research automation",
        "tagline": "Which webtoons are rising, why they are moving, and what readers are actually saying — researched, scored, and drafted automatically, then reviewed by a human.",
        "read_issue": "Read today's issue", "view_code": "View the code",
        "demo": "<strong>Demo data:</strong> this site is generated from clearly fictional sample titles and reviews to show the automation end to end. It is not live Naver or Kakao ranking data, and the pipeline contains no platform scraper.",
        "how": "How the automation works", "today": "Today's rising webtoons",
        "steps": [("Collect", "Authorized CSV/JSON or official/licensed feeds."),
                  ("Score", "Rank movement plus views, likes, comments growth."),
                  ("Analyze reviews", "Korean/English sentiment, themes, caution flags."),
                  ("Story angles", "Editorial ranking with a hook per title."),
                  ("Render", "Newsletter in Markdown, HTML, and this site."),
                  ("Human review", "Nothing is sent or published without a person.")],
        "chart": "chart rank", "editorial": "Editorial", "trend": "Trend", "reviews": "Reviews",
        "why": "Why it is rising", "angle": "Story angle", "saying": "What readers are saying",
        "who": "Who should read it", "watch": "Watch-outs",
        "issue": "Issue", "back": "← Back to today's briefing",
        "issue_note": "Generated automatically from fictional sample data for demonstration. A human editor reviews every issue before anything is sent to readers.",
        "footer": "Built with Muse", "source": "Source on GitHub", "medium": "Read the story on Medium",
        "footer_note": "Sample titles and reviews are fictional. Production use needs official, licensed, or otherwise authorized data.",
        "sentiment": ["strongly positive", "mostly positive", "strongly negative", "mostly negative", "mixed"],
    },
    "ko": {
        "lang": "ko", "kicker": "데일리 웹툰 리서치 자동화",
        "tagline": "어떤 웹툰이 뜨고 있는지, 왜 움직이는지, 독자들이 실제로 뭐라고 말하는지 — 자동으로 조사·채점·초안 작성하고, 사람이 최종 검토합니다.",
        "read_issue": "오늘의 이슈 읽기", "view_code": "코드 보기",
        "demo": "<strong>데모 데이터:</strong> 이 사이트는 자동화 전 과정을 보여주기 위해 명확히 허구인 샘플 제목과 리뷰로 생성됐습니다. 실제 네이버·카카오 순위 데이터가 아니며, 파이프라인에는 플랫폼 스크래퍼가 없습니다.",
        "how": "자동화는 이렇게 동작합니다", "today": "오늘의 급상승 웹툰",
        "steps": [("수집", "허가된 CSV/JSON 또는 공식·라이선스 피드."),
                  ("채점", "순위 변동과 조회·좋아요·댓글 증가율."),
                  ("리뷰 분석", "한/영 감성, 테마, 주의 신호."),
                  ("스토리 앵글", "작품별 훅을 담은 편집 랭킹."),
                  ("렌더링", "Markdown, HTML 뉴스레터와 이 사이트."),
                  ("사람 검토", "사람 승인 없이 발송·게시하지 않습니다.")],
        "chart": "차트 순위", "editorial": "편집 점수", "trend": "트렌드", "reviews": "리뷰",
        "why": "왜 뜨고 있나", "angle": "스토리 앵글", "saying": "독자들은 뭐라고 하나",
        "who": "누가 읽으면 좋을까", "watch": "주의점",
        "issue": "이슈", "back": "← 오늘의 브리핑으로 돌아가기",
        "issue_note": "데모용 허구 샘플 데이터로 자동 생성됐습니다. 독자에게 보내기 전에는 항상 사람이 검토합니다.",
        "footer": "Muse로 제작", "source": "GitHub 소스", "medium": "Medium에서 이야기 읽기",
        "footer_note": "샘플 제목과 리뷰는 허구입니다. 실제 운영에는 공식·라이선스·허가된 데이터가 필요합니다.",
        "sentiment": ["매우 긍정적", "대체로 긍정적", "매우 부정적", "대체로 부정적", "엇갈림"],
    },
}

THEME_KO = {
    "artwork and visual polish": "작화와 비주얼", "emotional payoff": "감동과 여운",
    "binge-worthy pacing": "몰입감 있는 전개", "humor and charm": "유머와 매력",
    "characters readers root for": "응원하게 되는 캐릭터", "plot twists and tension": "반전과 긴장감",
    "pacing concerns": "전개 속도 우려", "story logic concerns": "스토리 개연성 우려",
}
CAUTION_KO = {
    "Small review sample; treat sentiment as directional only.": "리뷰 표본이 작습니다. 감성은 방향성으로만 보세요.",
    "A substantial share of sampled reviews are negative; check recent chapters before recommending.": "부정 리뷰 비중이 큽니다. 추천 전에 최근 회차를 확인하세요.",
    "Polarized reader response; present both sides.": "독자 반응이 갈립니다. 양쪽을 함께 전하세요.",
    "Average supplied rating is below 3.5/5.": "평균 평점이 3.5/5 미만입니다.",
    "No reviews supplied; do not over-claim reader sentiment.": "리뷰가 없습니다. 독자 감성을 과장하지 마세요.",
}
GENRE_KO = {
    "comedy mystery": "코미디 미스터리", "slice of life": "일상", "fantasy romance": "판타지 로맨스",
    "wholesome fantasy": "힐링 판타지", "sci-fi action": "SF 액션",
}


def trend_reasons_ko(item) -> str:
    w = item.webtoon
    parts = []
    if w.rank:
        parts.append(f"현재 {w.rank}위")
    if w.rank and w.previous_rank and w.previous_rank > w.rank:
        parts.append(f"{w.previous_rank}위에서 {w.previous_rank - w.rank}계단 상승")
    for label, cur, prev in (("조회수", w.views, w.previous_views),
                             ("좋아요", w.likes, w.previous_likes),
                             ("댓글", w.comments, w.previous_comments)):
        if cur and prev:
            parts.append(f"{label} {round((cur / prev - 1) * 100)}% 증가")
    return "; ".join(parts)


def angle_ko(item) -> str:
    w = item.webtoon
    theme = THEME_KO.get(item.review.themes[0], "독자 반응") if item.review.themes else "독자 반응"
    if w.rank and w.previous_rank and w.previous_rank - w.rank >= 5:
        return f"{w.previous_rank - w.rank}계단 점프가 훅입니다. 이번 주에 뭔가 달라졌다는 신호죠. {theme}을 앞세우고 트렌드 지표를 설명하세요."
    return f"꾸준한 상승은 하루짜리 화제보다 입소문을 시사합니다. {theme}을 앞세워 소개하세요."


def who_ko(item) -> str:
    w = item.webtoon
    theme = THEME_KO.get(item.review.themes[0], "독자 반응") if item.review.themes else "독자 반응"
    return f"{GENRE_KO.get(w.genre, w.genre)} 이야기를 좋아하고 {theme}을 중시하는 독자."


def esc(value) -> str:
    return html.escape(str(value or ""))


def sentiment_label(score: float, lang: str = "en") -> str:
    labels = STRINGS[lang]["sentiment"]
    if score >= 0.45:
        return labels[0]
    if score >= 0.15:
        return labels[1]
    if score <= -0.45:
        return labels[2]
    if score <= -0.15:
        return labels[3]
    return labels[4]


def card(index: int, item, lang: str = "en") -> str:
    t = STRINGS[lang]
    w, r = item.webtoon, item.review
    themes = "".join(f"<span>{esc(THEME_KO.get(x, x) if lang == 'ko' else x)}</span>" for x in r.themes)
    keywords = "".join(f"<span>{esc(k)}</span>" for k in r.keywords)
    warn = ""
    if r.caution_flags:
        flags = [CAUTION_KO.get(f, f) if lang == "ko" else f for f in r.caution_flags]
        warn = f'<h3>{t["watch"]}</h3><p class="warn">{esc("; ".join(flags))}</p>'
    return f"""
<article class="card">
  <h2><span class="rank">#{index}</span> {esc(w.title)}</h2>
  <p class="meta">{esc(GENRE_KO.get(w.genre, w.genre) if lang == "ko" else w.genre)} · {esc(w.platform)} · {t["chart"]} #{esc(w.rank)}</p>
  <div class="scores">
    <span class="score">{t["editorial"]} <b>{item.editorial_score:.1f}</b>/100</span>
    <span class="score">{t["trend"]} <b>{item.trend_score:.1f}</b>/100</span>
    <span class="score">{t["reviews"]} <b>{r.review_count}</b> · {sentiment_label(r.sentiment_score, lang)}</span>
  </div>
  <p>{esc(w.summary)}</p>
  <h3>{t["why"]}</h3><p>{esc(trend_reasons_ko(item) if lang == "ko" else "; ".join(item.trend_reasons))}.</p>
  <h3>{t["angle"]}</h3><p>{esc(angle_ko(item) if lang == "ko" else item.story_angle)}</p>
  <h3>{t["saying"]}</h3>
  <p class="chips">{themes}{keywords}</p>
  <h3>{t["who"]}</h3><p>{esc(who_ko(item) if lang == "ko" else item.who_should_read)}</p>
  {warn}
</article>"""


def page(title: str, body: str, lang: str = "en", prefix: str = "") -> str:
    t = STRINGS[lang]
    switcher = (
        f'<nav class="lang"><a href="{prefix}index.html"'
        f'{" aria-current=\"page\"" if lang == "en" else ""}>English</a>·'
        f'<a href="{prefix}ko/index.html"'
        f'{" aria-current=\"page\"" if lang == "ko" else ""}>한국어</a></nav>'
    )
    return f"""<!DOCTYPE html>
<html lang="{t["lang"]}"><head><meta charset="utf-8">
<link rel="alternate" hreflang="en" href="{prefix}index.html">
<link rel="alternate" hreflang="ko" href="{prefix}ko/index.html">
<link rel="alternate" hreflang="x-default" href="{prefix}index.html">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="Daily rising-webtoon research and review analysis, generated by an open-source automation prototype built with Muse.">
<style>{CSS}</style></head><body>{switcher}{body}
<footer>{t["footer"]} · <a href="{REPO_URL}">{t["source"]}</a> · <a href="{MEDIUM_URL}">{t["medium"]}</a><br>
{t["footer_note"]}</footer>
</body></html>"""


def main() -> None:
    issue_date = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    config = load_config(ROOT / "config.example.json")
    adapter = FileAdapter(ROOT / "data/sample_webtoons.json", ROOT / "data/sample_reviews.json")
    webtoons = normalize_webtoons(adapter.fetch_webtoons())
    reviews = normalize_reviews(adapter.fetch_reviews())
    by_id: dict[str, list] = defaultdict(list)
    for review in reviews:
        by_id[review.webtoon_id].append(review)
    ranked = rank_webtoons(webtoons, by_id)[: int(config.get("top_n", 5))]
    title = str(config.get("newsletter_title") or "Rising Webtoons Daily")

    site = ROOT / "_site"
    if site.exists():
        shutil.rmtree(site)
    (site / "issues").mkdir(parents=True)
    for asset in ("workflow.gif", "workflow.svg"):
        src = ROOT / "assets" / asset
        if src.exists():
            shutil.copy(src, site / asset)

    for lang, base, prefix in (("en", site, ""), ("ko", site / "ko", "../")):
        t = STRINGS[lang]
        (base / "issues").mkdir(parents=True, exist_ok=True)
        cards = "\n".join(card(i, item, lang) for i, item in enumerate(ranked, 1))
        steps = "".join(
            f'<div class="step"><b>{i}. {name}</b>{desc}</div>'
            for i, (name, desc) in enumerate(t["steps"], 1)
        )
        index = page(
            title,
            f"""
<header>
  <p class="kicker">{t["kicker"]}</p>
  <h1>{esc(title)}</h1>
  <p>{t["tagline"]}</p>
  <p><a class="btn" href="issues/{issue_date}.html">{t["read_issue"]}</a>
  <a class="btn ghost" href="{REPO_URL}">{t["view_code"]}</a></p>
</header>
<main>
  <p class="note">{t["demo"]}</p>
  <img class="workflow" src="{prefix}workflow.gif" alt="Animated illustration of the automation workflow">
  <h2>{t["how"]}</h2>
  <div class="steps">{steps}</div>
  <h2>{t["today"]} · {esc(issue_date)}</h2>
  {cards}
</main>""",
            lang=lang, prefix=prefix,
        )
        (base / "index.html").write_text(index, encoding="utf-8")

        issue = page(
            f"{title} · {issue_date}",
            f"""
<header><p class="kicker">{esc(title)}</p><h1>{t["issue"]} · {esc(issue_date)}</h1>
<p><a href="../index.html">{t["back"]}</a></p></header>
<main>
  <p class="note">{t["issue_note"]}</p>
  {cards}
</main>""",
            lang=lang, prefix="../" + prefix,
        )
        (base / "issues" / f"{issue_date}.html").write_text(issue, encoding="utf-8")

    (site / "issues" / f"{issue_date}.md").write_text(
        render_markdown(ranked, issue_date, title), encoding="utf-8"
    )
    (site / "newsletter.html").write_text(
        render_html(ranked, issue_date, title), encoding="utf-8"
    )
    (site / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Built _site for {issue_date}: {len(ranked)} ranked titles")


if __name__ == "__main__":
    main()
