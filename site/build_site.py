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
img.workflow{width:100%;border-radius:18px;border:1px solid var(--line);margin:20px 0}
.btn{display:inline-block;background:var(--accent);color:#fff!important;text-decoration:none;font-weight:700;border-radius:999px;padding:10px 20px;margin:6px}
.btn.ghost{background:transparent;border:1px solid var(--line);color:var(--ink)!important}
"""


def esc(value) -> str:
    return html.escape(str(value or ""))


def sentiment_label(score: float) -> str:
    if score >= 0.45:
        return "strongly positive"
    if score >= 0.15:
        return "mostly positive"
    if score <= -0.45:
        return "strongly negative"
    if score <= -0.15:
        return "mostly negative"
    return "mixed"


def card(index: int, item) -> str:
    w, r = item.webtoon, item.review
    themes = "".join(f"<span>{esc(t)}</span>" for t in r.themes)
    keywords = "".join(f"<span>{esc(k)}</span>" for k in r.keywords)
    warn = ""
    if r.caution_flags:
        warn = f'<h3>Watch-outs</h3><p class="warn">{esc("; ".join(r.caution_flags))}</p>'
    return f"""
<article class="card">
  <h2><span class="rank">#{index}</span> {esc(w.title)}</h2>
  <p class="meta">{esc(w.genre)} · {esc(w.platform)} · chart rank #{esc(w.rank)}</p>
  <div class="scores">
    <span class="score">Editorial <b>{item.editorial_score:.1f}</b>/100</span>
    <span class="score">Trend <b>{item.trend_score:.1f}</b>/100</span>
    <span class="score">Reviews <b>{r.review_count}</b> · {sentiment_label(r.sentiment_score)}</span>
  </div>
  <p>{esc(w.summary)}</p>
  <h3>Why it is rising</h3><p>{esc("; ".join(item.trend_reasons))}.</p>
  <h3>Story angle</h3><p>{esc(item.story_angle)}</p>
  <h3>What readers are saying</h3>
  <p class="chips">{themes}{keywords}</p>
  <h3>Who should read it</h3><p>{esc(item.who_should_read)}</p>
  {warn}
</article>"""


def page(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="Daily rising-webtoon research and review analysis, generated by an open-source automation prototype built with Muse.">
<style>{CSS}</style></head><body>{body}
<footer>Built with Muse · <a href="{REPO_URL}">Source on GitHub</a> · <a href="{MEDIUM_URL}">Read the story on Medium</a><br>
Sample titles and reviews are fictional. Production use needs official, licensed, or otherwise authorized data.</footer>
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

    cards = "\n".join(card(i, item) for i, item in enumerate(ranked, 1))
    steps = "".join(
        f'<div class="step"><b>{i}. {name}</b>{desc}</div>'
        for i, (name, desc) in enumerate(
            [
                ("Collect", "Authorized CSV/JSON or official/licensed feeds."),
                ("Score", "Rank movement plus views, likes, comments growth."),
                ("Analyze reviews", "Korean/English sentiment, themes, caution flags."),
                ("Story angles", "Editorial ranking with a hook per title."),
                ("Render", "Newsletter in Markdown, HTML, and this site."),
                ("Human review", "Nothing is sent or published without a person."),
            ],
            1,
        )
    )
    index = page(
        title,
        f"""
<header>
  <p class="kicker">Daily webtoon research automation</p>
  <h1>{esc(title)}</h1>
  <p>Which webtoons are rising, why they are moving, and what readers are actually saying —
  researched, scored, and drafted automatically, then reviewed by a human.</p>
  <p><a class="btn" href="issues/{issue_date}.html">Read today's issue</a>
  <a class="btn ghost" href="{REPO_URL}">View the code</a></p>
</header>
<main>
  <p class="note"><strong>Demo data:</strong> this site is generated from clearly fictional sample
  titles and reviews to show the automation end to end. It is not live Naver or Kakao ranking data,
  and the pipeline contains no platform scraper.</p>
  <img class="workflow" src="workflow.gif" alt="Animated illustration of the automation workflow">
  <h2>How the automation works</h2>
  <div class="steps">{steps}</div>
  <h2>Today's rising webtoons · {esc(issue_date)}</h2>
  {cards}
</main>""",
    )
    (site / "index.html").write_text(index, encoding="utf-8")

    issue = page(
        f"{title} · {issue_date}",
        f"""
<header><p class="kicker">{esc(title)}</p><h1>Issue · {esc(issue_date)}</h1>
<p><a href="../index.html">← Back to today's briefing</a></p></header>
<main>
  <p class="note">Generated automatically from fictional sample data for demonstration.
  A human editor reviews every issue before anything is sent to readers.</p>
  {cards}
</main>""",
    )
    (site / "issues" / f"{issue_date}.html").write_text(issue, encoding="utf-8")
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
