# Rising Webtoons Daily

A small, standard-library-only Python prototype for a daily newsletter that:

1. ingests webtoon trend data and reader reviews from CSV/JSON,
2. normalizes and dedupes records,
3. scores rising titles from rank movement and engagement growth,
4. analyzes Korean/English reviews for sentiment, keywords, themes, and caution flags,
5. ranks titles editorially and drafts story angles, and
6. renders a dated newsletter in Markdown and HTML for human review.

> **Sample-data disclosure:** The bundled titles, creators, metrics, and reviews are
> fictional. They demonstrate the workflow and must not be presented as live
> Naver, Kakao, or any other platform rankings.

![Workflow illustration](assets/workflow.svg)

*Illustration created with Muse. It is not a screen recording.*

## Quick start

```bash
cd webtoon-newsletter-automation
PYTHONPATH=src python3 -m webtoon_newsletter run \
  --input data/sample_webtoons.json \
  --reviews data/sample_reviews.json \
  --config config.example.json \
  --date 2026-12-24 \
  --out-dir output
```

This writes:

- `output/newsletter-2026-12-24.md`
- `output/newsletter-2026-12-24.html`

A generated sample issue is also committed as
`output/sample-newsletter-2026-12-24.md` and
`output/sample-newsletter-2026-12-24.html`.

## Run tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Input schema

Webtoon records (JSON list, `{"webtoons": [...]}`, or CSV):

| Field | Meaning |
|---|---|
| `id` | Stable ID used to join reviews |
| `title`, `creator`, `platform`, `genre` | Display metadata |
| `rank`, `previous_rank` | Current and previous chart rank |
| `views`, `previous_views` | Current and previous view counts |
| `likes`, `previous_likes` | Current and previous like counts |
| `comments`, `previous_comments` | Current and previous comment counts |
| `url`, `summary` | Canonical link and one-line premise |

Numbers may be plain numbers or strings such as `1.2m`, `130만`, or `1,300,000`.

Review records (JSON list, `{"reviews": [...]}`, or CSV):

| Field | Meaning |
|---|---|
| `webtoon_id` | Matching webtoon `id` |
| `text` | Review text you are authorized to analyze |
| `rating` | Optional numeric rating |
| `date`, `source` | Optional provenance fields |

## Data sources and guardrails

This repository intentionally contains **no platform scraper**. Use one of:

- your own exports or manually maintained research sheets,
- an official platform API/feed,
- a licensed partner feed, or
- another source whose terms and license permit this use.

`src/webtoon_newsletter/adapters.py` defines the adapter interface and a
placeholder for an authorized feed. Keep API keys in environment variables or
GitHub Actions secrets. Paraphrase reviews, quote sparingly, link to originals,
and have a human editor verify every issue before sending.

## Website (GitHub Pages)

The automation result is published as a website:
**https://naturalkei.github.io/webtoon-newsletter-automation/** (English, default) ·
**https://naturalkei.github.io/webtoon-newsletter-automation/ko/** (한국어)

`site/build_site.py` runs the same pipeline and renders a static site
(landing page, today's ranked briefing, dated issue pages, workflow GIF)
into `_site/`. `.github/workflows/pages.yml` rebuilds and deploys it to
GitHub Pages automatically on every push to `main` and daily at 06:30 KST (08:30 backup)
Asia/Seoul. Build it locally with:

```bash
python3 site/build_site.py
```

## Community collectors (Instagram, X, YouTube Shorts, Naver, RSS)

`src/webtoon_newsletter/collectors.py` gathers community mentions through
official APIs and public feeds only — YouTube Data API v3 (Shorts), X API v2
recent search, Instagram Graph API Hashtag Search, Naver Search API
(blog/cafe), and RSS/Atom (incl. Naver Blog RSS). No login scraping, no
burner accounts. Mentions aggregate into a per-title social score and can be
converted into review records for the sentiment pipeline. Research notes,
quotas, and the open-source options considered (yt-dlp, trafilatura, Scrapy,
Playwright, feedparser, and why Instaloader/twscrape/snscrape were rejected)
are in `docs/social-collectors.md`.

```bash
export YOUTUBE_API_KEY=...
PYTHONPATH=src python3 -m webtoon_newsletter collect \
  --platform youtube --query "웹툰 추천" --out data/social-youtube.json
```

## Daily automation

`.github/workflows/daily-newsletter.yml` runs the tests and sample pipeline on a
daily schedule and uploads the generated Markdown/HTML as a workflow artifact.
It does **not** email subscribers. Connect a newsletter provider only after you
have a lawful data source, a reviewed template, and explicit sending approval.

## Project layout

```text
src/webtoon_newsletter/   pipeline package
data/                     fictional sample inputs
docs/                     process, storytelling, and Medium case study
assets/                   workflow GIF/PNG illustration
output/                   generated sample issue
tests/                    unittest suite
.github/workflows/        daily GitHub Actions workflow
```

## How Muse fits in

Muse can operate this repo as an editorial assistant: refresh authorized
inputs, run the pipeline, inspect anomalies, draft story angles, prepare the
issue for approval, and, only after approval, help publish or send it through a
connected provider. The human checkpoint is deliberate: automation gathers and
drafts; a person decides what readers receive.
