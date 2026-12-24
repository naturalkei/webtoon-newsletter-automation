# Community collectors: research and design

Goal: hear what communities are saying about rising webtoons — Instagram, X,
YouTube Shorts, Naver Blog/Cafe, and other public communities — and feed that
signal into the same scoring/review pipeline.

## What the research found

### Official APIs (what this project implements)

| Platform | Official route | Cost / limits | Notes |
|---|---|---|---|
| YouTube Shorts | Data API v3 `search.list` with `videoDuration=short` | Free; default ~100 search calls/day + 10,000 units/day for other methods | API key only for public data. Best first integration. |
| Naver Blog/Cafe | Search API (`blog`, `cafearticle`) on NAVER API HUB; legacy Developers Center keys work until 2027-06-30 | Free tier / monthly quota on API HUB | Title + snippet + link only. Paraphrase, link back. New registrations moved to API HUB in 2026. |
| Naver Blog RSS | `https://rss.blog.naver.com/{blog_id}.xml` | Free, no key | Sanctioned feed route for blogs you follow. |
| X | API v2 `GET /2/tweets/search/recent` | Pay-per-use (~$0.005/post read), last 7 days, ≤100/request | Bearer token. Set a spending cap in the Developer Console. |
| Instagram | Graph API Hashtag Search (`ig_hashtag_search` → `top_media`/`recent_media`) | Free but gated: Business/Creator account + App Review for Instagram Public Content Access; 30 unique hashtags / rolling 7 days | No username field on hashtag media. Plan hashtag budget weekly. |
| Generic communities | RSS/Atom feeds | Free | Reddit subreddits, blogs, forums with feeds. Implemented with stdlib XML (feedparser-compatible shape). |

### Open-source bases considered

| Project | License | Verdict |
|---|---|---|
| yt-dlp | Unlicense | Excellent for metadata of your own/licensed videos; not needed for search (official API covers it). Optional helper. |
| trafilatura | Apache-2.0 | Best-in-class article main-text extraction if a licensed source needs full text. Optional. |
| Scrapy | BSD-3-Clause | Mature crawler for *permitted* public pages with throttling/robots support. Optional, only where terms allow. |
| Playwright | Apache-2.0 | Browser rendering for allowed JS-heavy pages; never a login/bot-control bypass. Optional. |
| feedparser | BSD-2-Clause | RSS/Atom parsing; this project implements the subset it needs in stdlib to stay dependency-free. |
| tweepy | MIT | Fine X client, but stdlib `urllib` covers recent search; no dependency added. |
| Instaloader / instagrapi | MIT | Unofficial Instagram access; account-ban risk and ToS conflict. **Not used.** |
| twscrape / snscrape | MIT / GPL | Burner-account X scraping / degraded since 2023. **Not used.** |
| gallery-dl | GPL-2.0 | Media downloader; out of scope for text signals. |

Muse skills/connectors checked: Instagram and vidIQ connectors exist for
accounts the user manages and YouTube/Instagram/TikTok trend research, but a
portable open-source program should not depend on them — hence official APIs
with the user's own keys, stored in environment variables / Actions secrets.

## What was applied

`src/webtoon_newsletter/collectors.py` (stdlib only):

- `youtube_search()` — Shorts by default (`videoDuration=short`)
- `x_recent_search()` — last 7 days, public metrics
- `instagram_hashtag()` — two-step hashtag → top/recent media
- `naver_search()` — blog/cafe/news/web, API HUB or legacy keys
- `rss_collect()` — RSS 2.0 + Atom, incl. Naver Blog RSS
- `aggregate_signals()` — mentions + engagement per webtoon title → social score
- `mentions_to_reviews()` — matched mentions become review records for the
  existing sentiment/theme pipeline

CLI:

```bash
export YOUTUBE_API_KEY=...            # Google Cloud console
export NAVER_API_HUB_KEY_ID=... NAVER_API_HUB_KEY=...   # or NAVER_CLIENT_ID/SECRET
export X_BEARER_TOKEN=...             # X Developer Console (pay-per-use)
export INSTAGRAM_USER_ID=... INSTAGRAM_ACCESS_TOKEN=... # after App Review

PYTHONPATH=src python3 -m webtoon_newsletter collect --platform youtube --query "웹툰 추천" --out data/social-youtube.json
PYTHONPATH=src python3 -m webtoon_newsletter collect --platform naver_blog --query "웹툰 리뷰" --out data/social-naver.json
PYTHONPATH=src python3 -m webtoon_newsletter collect --platform x --query "웹툰 -is:retweet lang:ko" --out data/social-x.json
PYTHONPATH=src python3 -m webtoon_newsletter collect --platform instagram --query "웹툰추천" --out data/social-instagram.json
PYTHONPATH=src python3 -m webtoon_newsletter collect --platform rss --query "https://rss.blog.naver.com/{blog_id}.xml" --out data/social-rss.json
```

## Guardrails

- Official APIs/feeds only; respect quotas, robots, and each platform's terms.
- Snippets are paraphrased and linked, never republished wholesale.
- Keys live in environment variables / GitHub Actions secrets, never in git.
- Social buzz is a signal, not a ranking: it complements trend score and a
  human editor still approves every issue.

## Decision (2026-12-24): Naver skipped, RSS instead

NAVER API HUB requires a NAVER Cloud account with a registered payment card
even though the Search API is temporarily free. We skipped it and collect
keyless RSS instead: Bing News webtoon search feeds by default, configurable
in `config/feeds.json` (add Naver Blog RSS URLs there — no key, no card).

## Verification layer (2026-12-24)

Every collected YouTube mention passes `verification.py` before publishing:
spam/scam screen (off-platform lures, money promises, link farms), clickbait
and fake-news wording screen, AI-automation disclosure screen, channel
credibility (subscribers, upload volume, channel age via channels.list),
engagement sanity (like/view, comment/view via videos.list), and a
fact-check step that corroborates title claims against RSS headlines and
independent channels. Verdicts: verified / likely_ok / unverified / flagged.
Only verified and likely_ok appear on the site, with a trust score; the full
JSON keeps reasons and flags for human audit.

## Images with attribution (2026-12-24)

Mentions carry `image_url` + `image_credit`:
- YouTube: official API thumbnail, credit "{channel} · YouTube"
- RSS: media:content / media:thumbnail / enclosure / first in-article image,
  credit from the feed's source element (e.g. "전자신문 on MSN")
- Instagram: media_url, credit "Instagram"

Policy: hotlink the publisher's own image URL only — never download, rehost,
or crop. Every image renders with a visible "Source: {credit}" caption and
links back to the original post, so traffic and attribution go to the creator.

## Daily report (2026-12-24)

`report.py` reads collected items instead of just listing them:
- YouTube: full description + top-5 comments (official commentThreads API)
- RSS: feed text + article body fetched from the original link when reachable
- Extractive summarization (keyword/position scoring, no LLM dependency),
  theme clustering (IP expansion, platform moves, piracy, recommendations, AI),
  overview paragraph with recurring keywords
- Site main page shows "오늘의 리포트 / Daily report" with key threads, and each
  buzz card carries its item summary above the source caption

## Image research (2026-12-24)

`images.py` + CLI `research-images` finds an attributed cover image per topic:
1. Google Custom Search image API when GOOGLE_CSE_KEY/GOOGLE_CSE_CX secrets are set
   (CC-rights filter), 2. Openverse (CC images), 3. Wikimedia Commons (free media).
Queries come from genre keywords; results cache to data/image-research.json with
creator, license and source-page URL. The site credits each image visibly and
falls back to the AI-generated sample cover when research finds nothing.
No image-search scraping: Google Images HTML is never parsed.

Certainty gate (2026-12-24): a researched image is used only when every
significant title token appears in the candidate title/tags AND a
webtoon/manhwa/comic/novel/cover context word is present. Genre-similar or
uncertain images are never used; the AI sample cover is shown instead.
