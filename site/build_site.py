#!/usr/bin/env python3
"""Build the GitHub Pages site from the newsletter pipeline output.

Runs the same collect -> score -> analyze -> rank pipeline as the newsletter,
then renders a static site into _site/ for actions/deploy-pages.
Sample data is fictional and labeled as such on every page.
"""
from __future__ import annotations

import html
import json
import shutil
import sys
from collections import defaultdict
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from webtoon_newsletter.adapters import FileAdapter  # noqa: E402
from webtoon_newsletter.editorial import attributable_only, rank_webtoons, select_with_cooldown  # noqa: E402
from webtoon_newsletter.ingest import normalize_reviews, normalize_webtoons  # noqa: E402
from webtoon_newsletter.pipeline import load_config, seoul_today  # noqa: E402
from webtoon_newsletter.render import render_html, render_markdown  # noqa: E402
from webtoon_newsletter.analysis import analyze  # noqa: E402
from webtoon_newsletter.buzz import buzz_ranking, load_registry  # noqa: E402
from webtoon_newsletter.planning import build_post_plan, split_mentions  # noqa: E402
from webtoon_newsletter.report import build_report  # noqa: E402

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
.topnav{display:flex;gap:18px;justify-content:center;align-items:center;padding:16px;flex-wrap:wrap;border-bottom:1px solid var(--line)}
.topnav a{text-decoration:none;font-weight:700;color:var(--muted)}.topnav a:hover{color:var(--accent2)}
.topnav .brand{color:var(--ink);margin-right:auto}.topnav .lang{padding:0}
.hero{text-align:center;padding:56px 20px 8px}.hero .date{color:var(--accent);font-weight:800;letter-spacing:.14em;text-transform:uppercase}
.hero h1{font-size:clamp(2rem,5vw,3.2rem);margin:.15em 0}.hero p{color:var(--muted);max-width:680px;margin:0 auto}
.featured{border-color:var(--accent)}.list{list-style:none;padding:0}.list li{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:8px 0;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.list a{text-decoration:none;font-weight:700}
.buzzgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.buzzcard{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.buzzcard img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;background:#0e1430}
.buzzcard .body{padding:12px 14px}.buzzcard a{text-decoration:none;font-weight:700;color:var(--ink)}
.buzzcard figcaption{color:var(--muted);font-size:.82rem;margin-top:8px}figure{margin:0}
.cover{float:right;width:150px;margin:0 0 12px 18px;border-radius:12px;overflow:hidden;border:1px solid var(--line)}
.cover img{width:100%;display:block;aspect-ratio:3/4;object-fit:cover}
.cover figcaption{font-size:.72rem;color:var(--muted);padding:6px 8px;background:var(--card)}
@media(max-width:560px){.cover{float:none;width:100%;margin:0 0 14px}.cover img{aspect-ratio:16/9}}table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid var(--line);padding:10px;text-align:left;vertical-align:top}
code{background:#0e1430;border:1px solid var(--line);border-radius:6px;padding:1px 6px}pre{background:#0e1430;border:1px solid var(--line);border-radius:12px;padding:16px;overflow:auto}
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
    "martial arts drama": "무협 드라마", "comedy fantasy": "코미디 판타지", "thriller": "스릴러",
}



TITLE_KO = {
    "moonlit-bakery": "달빛 베이커리",
    "orbit-academy": "궤도 아카데미 제로",
    "grandma-detective": "할머니 탐정단",
    "paper-sword": "종이검 연대기",
    "seoul-rain-office": "서울, 비 오는 사무실",
    "villain-intern": "악당의 인턴",
    "deep-sea-radio": "심해 라디오",
    "tiny-dragon-cafe": "작은 용 카페",
}
SUMMARY_KO = {
    "moonlit-bakery": "밤의 제빵사가 손님에게 다정한 기억 하나를 다시 살게 해주는 빵을 판다.",
    "orbit-academy": "시험마다 중력이 바뀌는 우주정거장에서 훈련하는 생도들의 이야기.",
    "grandma-detective": "은퇴한 이웃들이 장 보러 가는 길에 작은 마을의 미스터리를 해결한다.",
    "paper-sword": "서예가의 붓놀림이 쇠락해가는 검술 문파의 비기가 된다.",
    "seoul-rain-office": "장마철, 동료들이 우산과 점심, 그리고 두 번째 기회를 나눈다.",
    "villain-intern": "마왕의 성에서 인사평가를 견뎌내려는 인턴의 생존기.",
    "deep-sea-radio": "심야 진행자가 아직 일어나지 않은 청취자들의 전화를 받는다.",
    "tiny-dragon-cafe": "손바닥만 한 용이 라테 아트와 손님 응대를 배워간다.",
}
KEYWORD_KO = {
    "funny": "웃김", "wholesome": "따뜻함", "characters": "캐릭터", "feel": "느낌",
    "like": "좋음", "life": "일상", "heartwarming": "훈훈함", "painfully": "아련함",
    "relatable": "공감", "emotional": "감동", "beautiful": "아름다움", "artwork": "작화",
    "gripping": "몰입감", "action": "액션", "great": "훌륭함", "mystery": "미스터리",
    "twist": "반전", "cute": "귀여움", "pure": "순수함", "healing": "힐링",
}


def display_title(webtoon, lang: str) -> str:
    if lang == "ko":
        return TITLE_KO.get(webtoon.id, webtoon.title_ko or webtoon.title)
    return webtoon.title


def display_summary(webtoon, lang: str) -> str:
    if lang == "ko":
        return SUMMARY_KO.get(webtoon.id, webtoon.summary_ko or webtoon.summary)
    return webtoon.summary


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



EXT = {
    "en": {
        "nav_today": "Today", "nav_webtoon": "Webtoon", "nav_webnovel": "Webnovel", "nav_archive": "Archive", "nav_program": "Program design",
        "todays_post": "Today's post", "top_pick": "Top pick today",
        "ranking": "Today's ranking", "browse_archive": "Browse the archive",
        "archive_intro": "Every daily issue, grouped by day, week, and month.",
        "by_day": "By day", "by_week": "By week", "by_month": "By month",
        "issues": "issues", "week": "Week", "archive": "Archive",
        "program_title": "Program design",
        "program_intro": "How the automation is designed: pipeline, scoring, review analysis, editorial storytelling, and automatic deployment.",
        "recent": "Recent issues", "see_all": "See all in the archive →",
        "buzz": "Community buzz · YouTube Shorts",
        "buzz_note": "Live mentions via the official YouTube Data API, filtered for spam, AI-automation and clickbait; ✓ = trust score.",
        "rss_buzz": "Community buzz · RSS headlines",
        "rss_note": "Keyless RSS collection (Bing News webtoon/webnovel search + configured feeds).", "source": "Source", "novel": "Webnovel trend research", "novel_note": "Webnovel mentions collected and verified the same way (YouTube Shorts + RSS).", "plan": "Post plan for today", "plan_note": "Draft plans from today's dominant threads — proposals for a human editor, not auto-published.", "angle_label": "Angle", "audience_label": "Reader", "outline_label": "Outline", "report": "Daily report", "report_note": "Collected videos and feeds are read and summarized; every summary links to its source.", "threads": "Key threads",
        "how_read": "How to read this briefing",
        "how_read_body": "The cards above are a buzz ranking from today's collected, verified mentions — not an official platform chart. A work is carded only when today's mentions name it and its author, publisher, and platform are all verified. The buzz score combines mention count, source diversity, cross-channel presence, and average trust score.",
    },
    "ko": {
        "nav_today": "오늘", "nav_webtoon": "웹툰", "nav_webnovel": "웹소설", "nav_archive": "아카이브", "nav_program": "프로그램 설계",
        "todays_post": "오늘의 포스트", "top_pick": "오늘의 톱 픽",
        "ranking": "오늘의 랭킹", "browse_archive": "아카이브 탐색",
        "archive_intro": "데일리 이슈를 일자별·주차별·월간으로 묶어 탐색할 수 있습니다.",
        "by_day": "일자별", "by_week": "주차별", "by_month": "월간",
        "issues": "개 이슈", "week": "주차", "archive": "아카이브",
        "program_title": "프로그램 설계",
        "program_intro": "자동화 설계: 파이프라인, 채점, 리뷰 분석, 편집 스토리텔링, 자동 배포까지.",
        "recent": "최근 이슈", "see_all": "아카이브에서 전체 보기 →",
        "buzz": "커뮤니티 버즈 · 유튜브 쇼츠",
        "buzz_note": "공식 YouTube Data API 실시간 멘션을 스팸·AI 자동화·낚시성 기준으로 걸렀습니다. ✓ = 신뢰 점수.",
        "rss_buzz": "커뮤니티 버즈 · RSS 헤드라인",
        "rss_note": "키 없이 수집하는 RSS입니다 (Bing 뉴스 웹툰·웹소설 검색 + 설정한 피드).", "source": "출처", "novel": "웹소설 트렌드 리서치", "novel_note": "웹툰과 같은 방식으로 수집·검증한 웹소설 멘션입니다 (유튜브 쇼츠 + RSS).", "plan": "오늘의 포스트 기획", "plan_note": "오늘의 주요 흐름에서 뽑은 기획안입니다. 자동 게시가 아닌 편집자 검토용 제안입니다.", "angle_label": "앵글", "audience_label": "독자", "outline_label": "구성", "report": "오늘의 리포트", "report_note": "수집한 영상과 피드를 읽고 요약한 리포트입니다. 각 요약은 출처로 연결됩니다.", "threads": "주요 흐름",
        "how_read": "이 브리핑 읽는 법",
        "how_read_body": "위 카드는 플랫폼 공식 순위가 아니라 오늘 수집·검증된 언급 기반 버즈 랭킹입니다. 오늘 언급에 실제로 등장하고 저작자·퍼블리셔·플랫폼이 모두 확인된 작품만 카드화하며, 버즈 점수는 언급 수·출처 다양성·채널 교차 여부·평균 신뢰 점수를 합쳐 계산합니다.",
    },
}

PROGRAM = {
    "en": [
        ("Pipeline", "Collect → Normalize → Score → Analyze reviews → Rank editorially → Render → Human review. Each stage is a small module in <code>src/webtoon_newsletter/</code>: <code>adapters</code>, <code>ingest</code>, <code>scoring</code>, <code>reviews</code>, <code>editorial</code>, <code>render</code>, <code>pipeline</code>, <code>cli</code>."),
        ("Data in", "CSV/JSON exports today; an adapter interface for official or licensed feeds tomorrow. No platform scraper, no invented live rankings. Numbers like <code>1.2m</code>, <code>130만</code>, <code>1,300,000</code> are normalized at ingest."),
        ("Trend scoring", "Rank movement plus growth in views, likes, and comments. A title climbing fast with surging comments can outrank a static #1 — momentum over position."),
        ("Review analysis", "A transparent Korean/English lexicon scores sentiment and surfaces themes (emotional payoff, binge-worthy pacing, pacing concerns…) plus caution flags for small samples and polarized response."),
        ("Editorial storytelling", "Editorial score = trend × 0.70 + sentiment points + review volume. Every pick gets a story angle, a reader match, and watch-outs, so the output reads like a briefing, not a chart dump."),
        ("Rendering & deployment", "One ranked dataset renders the Markdown newsletter, the HTML email draft, and this website (English default, Korean under <code>/ko/</code>). GitHub Actions rebuilds and deploys to GitHub Pages on every push to <code>main</code> and daily at 06:30 KST (08:30 backup)."),
        ("Community collectors", "Instagram hashtags, X recent search, YouTube Shorts, Naver Blog/Cafe, and RSS are collected through official APIs and public feeds only — no login scraping. Mentions aggregate into a per-title social score and feed the review pipeline. See <code>docs/social-collectors.md</code>."),
        ("Human checkpoint", "The daily workflow uploads the draft issue as an artifact for review. Email sending stays off until the data source, template, and approval process are ready."),
        ("Run it locally", "<pre>PYTHONPATH=src python3 -m webtoon_newsletter run \\\n  --input data/sample_webtoons.json \\\n  --reviews data/sample_reviews.json \\\n  --config config.example.json \\\n  --date 2026-12-24 --out-dir output\npython3 site/build_site.py</pre>"),
    ],
    "ko": [
        ("파이프라인", "수집 → 정규화 → 채점 → 리뷰 분석 → 편집 랭킹 → 렌더링 → 사람 검토. 각 단계는 <code>src/webtoon_newsletter/</code>의 작은 모듈입니다: <code>adapters</code>, <code>ingest</code>, <code>scoring</code>, <code>reviews</code>, <code>editorial</code>, <code>render</code>, <code>pipeline</code>, <code>cli</code>."),
        ("데이터 입력", "지금은 CSV/JSON, 이후에는 공식·라이선스 피드용 어댑터 인터페이스. 플랫폼 스크래퍼도, 지어낸 실시간 순위도 없습니다. <code>1.2m</code>, <code>130만</code>, <code>1,300,000</code> 같은 숫자는 수집 단계에서 정규화됩니다."),
        ("트렌드 채점", "순위 변동에 조회·좋아요·댓글 증가율을 더합니다. 댓글이 폭발하며 빠르게 오르는 작품이 고정된 1위를 앞설 수 있습니다 — 위치보다 모멘텀."),
        ("리뷰 분석", "투명한 한/영 사전으로 감성을 채점하고 테마(감동과 여운, 몰입감 있는 전개, 전개 속도 우려…)와 작은 표본·양극화 반응에 대한 주의 신호를 뽑습니다."),
        ("편집 스토리텔링", "편집 점수 = 트렌드 × 0.70 + 감성 점수 + 리뷰량. 작품마다 스토리 앵글, 추천 대상, 주의점을 붙여 차트 나열이 아닌 브리핑으로 읽히게 합니다."),
        ("렌더링과 배포", "하나의 랭킹 데이터로 Markdown 뉴스레터, HTML 이메일 초안, 이 웹사이트(영어 기본, 한국어는 <code>/ko/</code>)를 렌더링합니다. GitHub Actions가 <code>main</code> 푸시마다, 그리고 매일 오전 8시(KST)에 GitHub Pages로 자동 배포합니다."),
        ("커뮤니티 수집기", "인스타그램 해시태그, X 최근 검색, 유튜브 쇼츠, 네이버 블로그/카페, RSS를 공식 API와 공개 피드로만 수집합니다 — 로그인 스크래핑 없음. 멘션은 작품별 소셜 점수로 집계되어 리뷰 파이프라인에 들어갑니다. <code>docs/social-collectors.md</code> 참고."),
        ("사람 검토 지점", "데일리 워크플로는 초안 이슈를 검토용 아티팩트로 올립니다. 데이터 소스·템플릿·승인 절차가 준비될 때까지 이메일 발송은 꺼져 있습니다."),
        ("로컬 실행", "<pre>PYTHONPATH=src python3 -m webtoon_newsletter run \\\n  --input data/sample_webtoons.json \\\n  --reviews data/sample_reviews.json \\\n  --config config.example.json \\\n  --date 2026-12-24 --out-dir output\npython3 site/build_site.py</pre>"),
    ],
}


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


COVER_PALETTES = [("#f97316", "#7c2d12"), ("#38bdf8", "#0c4a6e"), ("#a78bfa", "#4c1d95"),
                  ("#34d399", "#064e3b"), ("#f472b6", "#831843"), ("#facc15", "#713f12"),
                  ("#60a5fa", "#1e3a8a"), ("#fb7185", "#881337")]


def cover_svg(webtoon, lang: str) -> str:
    """AI-generated sample cover art (fictional titles have no real covers)."""
    seed = sum(ord(c) for c in webtoon.id)
    c1, c2 = COVER_PALETTES[seed % len(COVER_PALETTES)]
    title = display_title(webtoon, lang)
    words, lines, cur = title.replace(",", " ").split(), [], ""
    for word in words:
        if len(cur) + len(word) > 9 and cur:
            lines.append(cur); cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    text = "".join(
        f'<text x="150" y="{300 + i * 44}" text-anchor="middle" font-size="34" '
        f'font-weight="800" fill="#ffffff" font-family="sans-serif">{esc(line)}</text>'
        for i, line in enumerate(lines[:3]))
    genre = GENRE_KO.get(webtoon.genre, webtoon.genre) if lang == "ko" else webtoon.genre
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>'
            f'<rect width="300" height="400" fill="url(#g)"/>'
            f'<circle cx="{60 + seed % 180}" cy="{80 + seed % 60}" r="70" fill="#ffffff" opacity="0.18"/>'
            f'<circle cx="{220 - seed % 120}" cy="180" r="46" fill="#ffffff" opacity="0.12"/>'
            f'<text x="150" y="120" text-anchor="middle" font-size="64" font-weight="900" '
            f'fill="#ffffff" opacity="0.92" font-family="sans-serif">{esc(title[:1])}</text>'
            f'{text}'
            f'<text x="150" y="372" text-anchor="middle" font-size="17" fill="#ffffff" '
            f'opacity="0.85" font-family="sans-serif">{esc(genre)}</text></svg>')


RESEARCHED = {}
_research_path = ROOT / "data" / "image-research.json"
if _research_path.exists():
    try:
        RESEARCHED = json.loads(_research_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        RESEARCHED = {}


def card(index: int, item, lang: str = "en", prefix: str = "") -> str:
    t = STRINGS[lang]
    w, r = item.webtoon, item.review
    themes = "".join(f"<span>{esc(THEME_KO.get(x, x) if lang == 'ko' else x)}</span>" for x in r.themes)
    keywords = "".join(f"<span>{esc(KEYWORD_KO.get(k, k) if lang == 'ko' else k)}</span>" for k in r.keywords)
    warn = ""
    if r.caution_flags:
        flags = [CAUTION_KO.get(f, f) if lang == "ko" else f for f in r.caution_flags]
        warn = f'<h3>{t["watch"]}</h3><p class="warn">{esc("; ".join(flags))}</p>'
    found = RESEARCHED.get(w.id)
    if found and found.get("image_url"):
        src_label = "출처" if lang == "ko" else "Source"
        credit = f'{src_label}: <a href="{esc(found.get("source_url", ""))}">{esc(found.get("credit", ""))}</a> · {esc(found.get("license", ""))}'
        cover_img = f'<img loading="lazy" src="{esc(found["image_url"])}" alt="{esc(display_title(w, lang))}">'
    else:
        credit = "출처: AI 제작 샘플 표지" if lang == "ko" else "Source: AI-generated sample cover"
        cover_img = f'<img loading="lazy" src="{prefix}assets/covers/{esc(w.id)}-{lang}.svg" alt="{esc(display_title(w, lang))}">'
    return f"""
<article class="card">
  <figure class="cover">{cover_img}<figcaption>{credit}</figcaption></figure>
  <h2><span class="rank">#{index}</span> {esc(display_title(w, lang))}</h2>
  <p class="meta">{esc(GENRE_KO.get(w.genre, w.genre) if lang == "ko" else w.genre)} · {esc(w.creator)} · {esc("샘플 출판사" if lang == "ko" and w.publisher == "Sample Publisher" else w.publisher)} · {esc("샘플 플랫폼" if lang == "ko" and w.platform == "Sample Platform" else w.platform)} · {t["chart"]} #{esc(w.rank)}</p>
  <div class="scores">
    <span class="score">{t["editorial"]} <b>{item.editorial_score:.1f}</b>/100</span>
    <span class="score">{t["trend"]} <b>{item.trend_score:.1f}</b>/100</span>
    <span class="score">{t["reviews"]} <b>{r.review_count}</b> · {sentiment_label(r.sentiment_score, lang)}</span>
  </div>
  <p>{esc(display_summary(w, lang))}</p>
  <h3>{t["why"]}</h3><p>{esc(trend_reasons_ko(item) if lang == "ko" else "; ".join(item.trend_reasons))}.</p>
  <h3>{t["angle"]}</h3><p>{esc(angle_ko(item) if lang == "ko" else item.story_angle)}</p>
  <h3>{t["saying"]}</h3>
  <p class="chips">{themes}{keywords}</p>
  <h3>{t["who"]}</h3><p>{esc(who_ko(item) if lang == "ko" else item.who_should_read)}</p>
  {warn}
</article>"""


def page(title: str, body: str, lang: str = "en", prefix: str = "") -> str:
    t = STRINGS[lang]
    e = EXT[lang]
    base = prefix + ("ko/" if lang == "ko" else "")
    switcher = (
        f'<nav class="topnav"><a class="brand" href="{base}index.html">Rising Webtoons Daily</a>'
        f'<a href="{base}index.html">{e["nav_today"]}</a>'
        f'<a href="{base}webtoon/index.html">{e["nav_webtoon"]}</a>'
        f'<a href="{base}webnovel/index.html">{e["nav_webnovel"]}</a>'
        f'<a href="{base}archive/index.html">{e["nav_archive"]}</a>'
        f'<a href="{base}program/index.html">{e["nav_program"]}</a>'
        f'<span class="lang"><a href="{prefix}index.html"'
        f'{" aria-current=\"page\"" if lang == "en" else ""}>English</a>·'
        f'<a href="{prefix}ko/index.html"'
        f'{" aria-current=\"page\"" if lang == "ko" else ""}>한국어</a></span></nav>'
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
    issue_date = sys.argv[1] if len(sys.argv) > 1 else seoul_today().isoformat()
    config = load_config(ROOT / "config.example.json")
    adapter = FileAdapter(ROOT / "data/sample_webtoons.json", ROOT / "data/sample_reviews.json")
    webtoons = attributable_only(normalize_webtoons(adapter.fetch_webtoons()))
    reviews = normalize_reviews(adapter.fetch_reviews())
    by_id: dict[str, list] = defaultdict(list)
    for review in reviews:
        by_id[review.webtoon_id].append(review)
    ranked_all = rank_webtoons(webtoons, by_id)
    title = str(config.get("newsletter_title") or "Rising Webtoons Daily")

    site = ROOT / "_site"
    if site.exists():
        shutil.rmtree(site)
    (site / "issues").mkdir(parents=True)
    covers = site / "assets" / "covers"
    covers.mkdir(parents=True)
    for w in webtoons:
        for lang in ("en", "ko"):
            (covers / f"{w.id}-{lang}.svg").write_text(cover_svg(w, lang), encoding="utf-8")
    for asset in ("workflow.gif", "workflow.svg"):
        src = ROOT / "assets" / asset
        if src.exists():
            shutil.copy(src, site / asset)

    def buzz_cards(mentions, lang):
        e = EXT[lang]
        cards = []
        for m in mentions:
            img = ""
            if m.get("image_url"):
                img = (f'<a href="{esc(m.get("url", ""))}"><img loading="lazy" '
                       f'src="{esc(m["image_url"])}" alt="{esc(m.get("title", ""))}"></a>')
            trust = m.get("verification", {}).get("trust_score")
            trust_txt = f" · ✓ {trust}" if trust is not None else ""
            credit = m.get("image_credit") or m.get("author", "")
            cards.append(
                f'<figure class="buzzcard">{img}<div class="body">'
                f'<a href="{esc(m.get("url", ""))}">{esc(m.get("title", ""))}</a>'
                + (f'<p class="note">{esc(m["summary"])}</p>' if m.get("summary") else "")
                + f'<figcaption>{e["source"]}: {esc(credit)}{trust_txt}</figcaption>'
                f'</div></figure>')
        return f'<div class="buzzgrid">{"".join(cards)}</div>'

    def buzz_cards_html(cards, lang):
        ko = lang == "ko"
        out = []
        for i, c in enumerate(cards, 1):
            title = c["title"] if ko else c.get("title_en", c["title"])
            evidence = "".join(
                f'<li><a href="{esc(m.get("url", ""))}">{esc(m.get("title", ""))}</a> '
                f'({esc(m.get("image_credit") or m.get("author", ""))})</li>'
                for m in c["mentions"][:3])
            attribution = " · ".join(dict.fromkeys(
                [c["creator"], c["publisher"], c["platform"]]))
            out.append(
                f'<article class="card"><h2><span class="rank">#{i}</span> {esc(title)}</h2>'
                f'<p class="meta">{esc(c.get("genre", ""))} · {esc(attribution)}</p>'
                f'<div class="scores"><span class="score">{"버즈 점수" if ko else "Buzz score"} '
                f'<b>{c["buzz_score"]}</b>/100</span>'
                f'<span class="score">{"언급" if ko else "Mentions"} <b>{c["mention_count"]}</b></span>'
                f'<span class="score">{"출처" if ko else "Sources"} <b>{c["source_count"]}</b></span></div>'
                f'<p class="note">{"플랫폼 공식 순위가 아니라 오늘 수집·검증된 언급 기반 버즈 랭킹입니다." if ko else "Buzz ranking from today's collected, verified mentions — not an official platform chart."} '
                f'<a href="{esc(c.get("source", ""))}">{"작품 정보 출처" if ko else "Work info source"}</a></p>'
                f'<ul class="list">{evidence}</ul></article>')
        return "".join(out)

    def deep_section(items, report, lang):
        if not items:
            return ""
        a = analyze(items, report["themes"] if report else [], lang=lang)
        ko = lang == "ko"
        brief = "".join(f"<li>{esc(b)}</li>" for b in a["brief"])
        entities = "".join(
            f'<tr><td>{esc(e["name"])}</td><td>{e["count"]}</td><td>{e["share"]}%</td>'
            f'<td>{esc("·".join(e["platforms"]))}</td></tr>' for e in a["entities"][:8])
        genres = "".join(
            f'<tr><td>{esc(g["name"])}</td><td>{g["count"]}</td><td>{g["share"]}%</td></tr>'
            for g in a["genres"][:8])
        signals = "".join(
            f'<tr><td>{esc(t["name"])}</td><td>{t["count"]} ({t["share"]}%)</td>'
            f'<td>{t["strength"]}</td><td>{t["avg_trust"] or "-"}</td>'
            f'<td>{esc(t["implication"])}</td></tr>' for t in a["theme_signals"])
        watch = "".join(f"<li>{esc(w)}</li>" for w in a["watchlist"])
        risks = "".join(f"<li>{esc(r)}</li>" for r in a["risks"])
        L = ({"brief": "핵심 요약 (수집 근거 기반)", "entity": "주체별 언급", "genre": "장르 수요 신호",
              "signal": "흐름별 신호 강도·함의", "watch": "지켜볼 것", "risk": "리스크·한계",
              "name": "이름", "count": "건수", "share": "비중", "where": "확인 채널",
              "strength": "강도/100", "trust": "평균 신뢰", "impl": "함의"}
             if ko else
             {"brief": "Executive brief (evidence-based)", "entity": "Entity mentions",
              "genre": "Genre demand signals", "signal": "Theme signal strength & implications",
              "watch": "Watchlist", "risk": "Risks & limits", "name": "Name", "count": "Items",
              "share": "Share", "where": "Channels", "strength": "Strength/100",
              "trust": "Avg trust", "impl": "Implication"})
        html = f'<h3>{L["brief"]}</h3><ul class="list">{brief}</ul>'
        if entities:
            html += (f'<h3>{L["entity"]}</h3><table><tr><th>{L["name"]}</th><th>{L["count"]}</th>'
                     f'<th>{L["share"]}</th><th>{L["where"]}</th></tr>{entities}</table>')
        if genres:
            html += (f'<h3>{L["genre"]}</h3><table><tr><th>{L["name"]}</th><th>{L["count"]}</th>'
                     f'<th>{L["share"]}</th></tr>{genres}</table>')
        if signals:
            html += (f'<h3>{L["signal"]}</h3><table><tr><th>{L["name"]}</th><th>{L["count"]}</th>'
                     f'<th>{L["strength"]}</th><th>{L["trust"]}</th><th>{L["impl"]}</th></tr>{signals}</table>'
                     + ('<p class="note">한 항목이 여러 흐름에 동시에 속할 수 있어 비중 합계는 100%를 넘을 수 있습니다.</p>' if ko
                        else '<p class="note">One item can belong to several themes, so shares can sum above 100%.</p>'))
        html += f'<h3>{L["watch"]}</h3><ul class="list">{watch}</ul>'
        html += f'<h3>{L["risk"]}</h3><ul class="list">{risks}</ul>'
        return html

    # --- Archive: today + previous 13 days (deterministic sample variation) ---
    def ranked_for(days_ago: int):
        if days_ago == 0:
            return ranked_all
        varied = []
        for w in webtoons:
            v = deepcopy(w)
            seed = sum(ord(c) for c in w.id)
            factor = max(0.35, 1 - days_ago * 0.045 + ((seed + days_ago * 7) % 9 - 4) * 0.02)
            for attr in ("views", "likes", "comments", "previous_views", "previous_likes", "previous_comments"):
                val = getattr(v, attr)
                if val:
                    setattr(v, attr, val * factor)
            if v.rank:
                v.rank = max(1, v.rank + ((seed + days_ago) % 5) - 2)
            if v.previous_rank:
                v.previous_rank = max(1, v.previous_rank + ((seed + days_ago * 3) % 5) - 2)
            varied.append(v)
        return rank_webtoons(varied, by_id)

    end_date = date.fromisoformat(issue_date)
    # 30-day mention cooldown: simulate the previous 44 days in order so a
    # title featured on any earlier day is replaced by another title for a
    # month. Deterministic, so every rebuild agrees on the history.
    history: dict[str, str] = {}
    selected_by_date = {}
    for days_ago in range(44, -1, -1):
        d = end_date - timedelta(days=days_ago)
        picked = select_with_cooldown(
            ranked_for(days_ago), history, d,
            int(config.get("top_n", 5)), int(config.get("mention_cooldown_days", 30)))
        selected_by_date[d] = picked
        for item in picked:
            history[item.webtoon.id] = d.isoformat()
    ranked = selected_by_date[end_date]
    issues = []
    for days_ago in range(14):
        d = end_date - timedelta(days=days_ago)
        issues.append((d, selected_by_date[d]))
    issues.sort(key=lambda x: x[0], reverse=True)

    def week_key(d):
        iso = d.isocalendar()
        return f"{iso[0]}-W{iso[1]:02d}"

    def month_key(d):
        return d.strftime("%Y-%m")

    for lang, base, prefix in (("en", site, ""), ("ko", site / "ko", "../")):
        t, e = STRINGS[lang], EXT[lang]
        (base / "issues").mkdir(parents=True, exist_ok=True)
        (base / "archive" / "day").mkdir(parents=True, exist_ok=True)
        (base / "archive" / "week").mkdir(parents=True, exist_ok=True)
        (base / "archive" / "month").mkdir(parents=True, exist_ok=True)
        (base / "program").mkdir(parents=True, exist_ok=True)

        def cards_for(items, root_prefix=None):
            return "\n".join(card(i, item, lang, prefix if root_prefix is None else root_prefix)
                             for i, item in enumerate(items, 1))

        def issue_page(d, items, root_prefix):
            return page(
                f"{title} · {d.isoformat()}",
                f"""
<header><p class="kicker">{esc(title)}</p><h1>{t["issue"]} · {d.isoformat()}</h1>
<p><a href="{root_prefix}archive/index.html">{e["browse_archive"]}</a></p></header>
<main>
  <p class="note">{t["issue_note"]}</p>
  {cards_for(items, root_prefix)}
</main>""",
                lang=lang, prefix=root_prefix,
            )

        # Day pages (+ legacy /issues/ path)
        for d, items in issues:
            (base / "archive" / "day" / f"{d.isoformat()}.html").write_text(
                issue_page(d, items, prefix + "../../"), encoding="utf-8")
            (base / "issues" / f"{d.isoformat()}.html").write_text(
                issue_page(d, items, prefix + "../"), encoding="utf-8")

        # Week / month pages
        for key_fn, folder, label in ((week_key, "week", e["by_week"]), (month_key, "month", e["by_month"])):
            groups = {}
            for d, items in issues:
                groups.setdefault(key_fn(d), []).append((d, items))
            for key, group in groups.items():
                rows = "".join(
                    f'<li><a href="../day/{d.isoformat()}.html">{d.isoformat()}</a>'
                    f'<span>{esc(display_title(items[0].webtoon, lang))} · {items[0].editorial_score:.1f}</span></li>'
                    for d, items in group
                )
                (base / "archive" / folder / f"{key}.html").write_text(
                    page(f"{label} {key}",
                         f'<header><p class="kicker">{e["archive"]}</p><h1>{label} · {key}</h1></header>'
                         f'<main><ul class="list">{rows}</ul></main>',
                         lang=lang, prefix=prefix + "../../"),
                    encoding="utf-8")

        # Archive hub
        def group_rows(key_fn, folder):
            groups = {}
            for d, items in issues:
                groups.setdefault(key_fn(d), []).append((d, items))
            return "".join(
                f'<li><a href="{folder}/{key}.html">{key}</a><span>{len(group)} {e["issues"]}</span></li>'
                for key, group in sorted(groups.items(), reverse=True)
            )

        day_rows = "".join(
            f'<li><a href="day/{d.isoformat()}.html">{d.isoformat()}</a>'
            f'<span>{esc(display_title(items[0].webtoon, lang))} · {items[0].editorial_score:.1f}</span></li>'
            for d, items in issues
        )
        (base / "archive" / "index.html").write_text(
            page(e["archive"],
                 f'<header><p class="kicker">{esc(title)}</p><h1>{e["archive"]}</h1>'
                 f'<p>{e["archive_intro"]}</p></header><main>'
                 f'<h2>{e["by_day"]}</h2><ul class="list">{day_rows}</ul>'
                 f'<h2>{e["by_week"]}</h2><ul class="list">{group_rows(week_key, "week")}</ul>'
                 f'<h2>{e["by_month"]}</h2><ul class="list">{group_rows(month_key, "month")}</ul>'
                 f'</main>',
                 lang=lang, prefix=prefix + "../"),
            encoding="utf-8")

        # Program design page
        steps = "".join(
            f'<div class="step"><b>{i}. {name}</b>{desc}</div>'
            for i, (name, desc) in enumerate(t["steps"], 1)
        )
        sections = "".join(
            f'<article class="card"><h2>{name}</h2><p>{body}</p></article>'
            for name, body in PROGRAM[lang]
        )
        (base / "program" / "index.html").write_text(
            page(e["program_title"],
                 f'<header><p class="kicker">{esc(title)}</p><h1>{e["program_title"]}</h1>'
                 f'<p>{e["program_intro"]}</p></header><main>'
                 f'<img class="workflow" src="{prefix}../workflow.gif" alt="Animated illustration of the automation workflow">'
                 f'<div class="steps">{steps}</div>{sections}'
                 f'<p><a class="btn" href="{REPO_URL}">{t["view_code"]}</a></p></main>',
                 lang=lang, prefix=prefix + "../"),
            encoding="utf-8")

        # Community buzz (live YouTube mentions when collected)
        buzz = []
        buzz_html = report_html = report_toon_html = report_novel_html = toon_html = novel_html = plan_section = plan_toon = plan_novel = deep_toon = deep_novel = ""
        mentions, rss_mentions = [], []
        social_path = ROOT / "data" / "social-youtube.json"
        if social_path.exists():
            try:
                mentions = [m for m in json.loads(social_path.read_text(encoding="utf-8")).get("mentions", [])
                            if m.get("verification", {}).get("verdict", "likely_ok") in ("verified", "likely_ok")][:5]
            except (ValueError, OSError):
                mentions = []
        novel_path = ROOT / "data" / "social-youtube-novel.json"
        novel_mentions = []
        if novel_path.exists():
            try:
                novel_mentions = [m for m in json.loads(novel_path.read_text(encoding="utf-8")).get("mentions", [])
                                  if m.get("verification", {}).get("verdict", "likely_ok") in ("verified", "likely_ok")][:5]
            except (ValueError, OSError):
                novel_mentions = []
        rss_path = ROOT / "data" / "social-rss.json"
        if rss_path.exists():
            try:
                rss_mentions = json.loads(rss_path.read_text(encoding="utf-8")).get("mentions", [])[:12]
            except (ValueError, OSError):
                rss_mentions = []
        if mentions or rss_mentions or novel_mentions:
            _, rss_novel = split_mentions(rss_mentions)
            rss_mentions = [m for m in rss_mentions if m not in rss_novel][:8]
            novel_mentions = (novel_mentions + rss_novel)[:8]
            # Each tab gets a report built from its own collection only;
            # reusing the combined report made the webnovel tab quote
            # webtoon counts (and vice versa).
            report_toon = build_report(mentions + rss_mentions, lang=lang)
            report_novel = build_report(novel_mentions, lang=lang) if novel_mentions else None
            report = build_report(mentions + rss_mentions + novel_mentions, lang=lang)
            by_id = {i.get("id"): i for i in report["items"]}
            mentions = [by_id.get(m.get("id"), m) for m in mentions]
            rss_mentions = [by_id.get(m.get("id"), m) for m in rss_mentions]
            novel_mentions = [by_id.get(m.get("id"), m) for m in novel_mentions]

            def report_section(rep):
                if not rep or not rep["items"]:
                    return ""
                threads = "".join(
                    f'<li><strong>{esc(t["name"])}</strong> ({t["count"]}) — {esc(" / ".join(t["titles"]))}</li>'
                    for t in rep["themes"])
                return (f'<h2>{e["report"]}</h2><p class="note">{e["report_note"]}</p>'
                        f'<p>{esc(rep["overview"])}</p>'
                        + (f'<h3>{e["threads"]}</h3><ul class="list">{threads}</ul>' if threads else ""))

            report_html = report_section(report)
            report_toon_html = report_section(report_toon)
            report_novel_html = report_section(report_novel)
            if mentions:
                toon_html += (f'<h2>{e["buzz"]}</h2><p class="note">{e["buzz_note"]}</p>'
                              + buzz_cards(mentions, lang))
            if rss_mentions:
                toon_html += (f'<h2>{e["rss_buzz"]}</h2><p class="note">{e["rss_note"]}</p>'
                              + buzz_cards(rss_mentions, lang))
            if novel_mentions:
                novel_html += (f'<h2>{e["novel"]}</h2><p class="note">{e["novel_note"]}</p>'
                              + buzz_cards(novel_mentions, lang))
            def plan_for(rep):
                plans = build_post_plan(rep, lang=lang) if rep else []
                if not plans:
                    return ""
                plan_html = "".join(
                    f'<article class="card"><h3>{esc(pl["title"])}</h3>'
                    f'<p><strong>{e["angle_label"]}</strong> · {esc(pl["angle"])}</p>'
                    f'<p><strong>{e["audience_label"]}</strong> · {esc(pl["audience"])}</p>'
                    f'<p><strong>{e["outline_label"]}</strong></p><ul class="list">'
                    + "".join(f'<li>{esc(o)}</li>' for o in pl["outline"]) + '</ul></article>'
                    for pl in plans)
                return f'<h2>{e["plan"]}</h2><p class="note">{e["plan_note"]}</p>' + plan_html

            plan_section = plan_for(report)
            plan_toon = plan_for(report_toon)
            plan_novel = plan_for(report_novel)
            registry = load_registry(ROOT / "data" / "known_works.json")
            all_mentions = []
            for fname in ("social-youtube.json", "social-rss.json", "social-youtube-novel.json"):
                fpath = ROOT / "data" / fname
                if fpath.exists():
                    try:
                        all_mentions += json.loads(fpath.read_text(encoding="utf-8")).get("mentions", [])
                    except (ValueError, OSError):
                        pass
            buzz = buzz_ranking(all_mentions, registry)
            deep_toon = deep_section(mentions + rss_mentions, report_toon, lang)
            deep_novel = deep_section(novel_mentions, report_novel, lang)
            # Home quotes the combined collection, so its deep analysis must
            # use the combined basis too — reusing the per-tab sections made
            # the home percentages divide by the webtoon-tab count (13)
            # under a 20-item report, with a second unlabeled novel section.
            deep_all = deep_section(mentions + rss_mentions + novel_mentions,
                                    report, lang)
            buzz_html = report_html + deep_all + toon_html + novel_html + plan_section

        # Main page: focused on today's post
        today_d, today_items = issues[0]
        top = today_items[0]
        recent = "".join(
            f'<li><a href="archive/day/{d.isoformat()}.html">{d.isoformat()}</a>'
            f'<span>{esc(display_title(items[0].webtoon, lang))}</span></li>'
            for d, items in issues[1:6]
        )
        index = page(
            title,
            f"""
<section class="hero">
  <p class="date">{e["todays_post"]} · {today_d.isoformat()}</p>
  <h1>{esc(title)}</h1>
  <p>{t["tagline"]}</p>
</section>
<main>
  {buzz_cards_html(buzz, lang) if buzz else f'<p class="note">{t["demo"]}</p><h2>{e["top_pick"]}</h2>' + card(1, top, lang, prefix) + f'<h2>{e["ranking"]}</h2>' + cards_for(today_items)}
  <article class="card"><h2>{e["how_read"]}</h2><p>{e["how_read_body"]}</p>
  <p><a href="program/index.html">{e["nav_program"]} →</a></p></article>
  {buzz_html}
  <h2>{e["recent"]}</h2>
  <ul class="list">{recent}</ul>
  <p><a href="archive/index.html">{e["see_all"]}</a></p>
</main>""",
            lang=lang, prefix=prefix,
        )
        (base / "index.html").write_text(index, encoding="utf-8")

        # Separate tabs: webtoon post and webnovel post, rebuilt daily
        tab_prefix = prefix + "../"
        (base / "webtoon").mkdir(exist_ok=True)
        (base / "webtoon" / "index.html").write_text(page(
            f'{e["nav_webtoon"]} · {title}',
            f'<section class="hero"><p class="date">{e["todays_post"]} · {today_d.isoformat()}</p>'
            f'<h1>{e["nav_webtoon"]}</h1></section><main>'
            + (buzz_cards_html(buzz, lang) if buzz else
               f'<p class="note">{t["demo"]}</p>'
               f'<h2>{e["top_pick"]}</h2>{card(1, top, lang, tab_prefix)}'
               f'<h2>{e["ranking"]}</h2>{cards_for(today_items, tab_prefix)}')
            + report_toon_html + deep_toon + toon_html + plan_toon + '</main>',
            lang=lang, prefix=tab_prefix), encoding="utf-8")
        (base / "webnovel").mkdir(exist_ok=True)
        (base / "webnovel" / "index.html").write_text(page(
            f'{e["nav_webnovel"]} · {title}',
            f'<section class="hero"><p class="date">{e["todays_post"]} · {today_d.isoformat()}</p>'
            f'<h1>{e["nav_webnovel"]}</h1></section><main>'
            + (novel_html or f'<p class="note">{e["novel_note"]}</p>')
            + deep_novel + report_novel_html + plan_novel + '</main>',
            lang=lang, prefix=tab_prefix), encoding="utf-8")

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
