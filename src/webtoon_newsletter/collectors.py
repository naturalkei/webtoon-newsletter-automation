"""Community-signal collectors for Instagram, X, YouTube Shorts, Naver Blog/Cafe, and RSS.

Design rule: official APIs and public feeds only. This module deliberately
does not scrape logged-in pages, bypass bot controls, or use burner accounts
(the failure mode of tools like instaloader/twscrape/snscrape for this use).
Credentials come from environment variables; nothing is stored in the repo.

Researched bases (see docs/social-collectors.md):
- YouTube Data API v3 search.list (official; ~100 search calls/day default)
- X API v2 recent search (official; pay-per-use, last 7 days)
- Instagram Graph API Hashtag Search (official; App Review + professional
  account, 30 unique hashtags / rolling 7 days)
- Naver Search API blog/cafe (official; NAVER API HUB, legacy Developers
  Center keys work until 2027-06-30) and Naver Blog RSS
- Generic RSS/Atom (feedparser-style, implemented with stdlib XML here)
Optional OSS helpers if you outgrow stdlib: yt-dlp (Unlicense, metadata for
your own/licensed videos), trafilatura (Apache-2.0, article text extraction),
Scrapy (BSD-3, permitted public pages), Playwright (Apache-2.0, rendering).
"""
from __future__ import annotations

import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field


@dataclass
class SocialMention:
    platform: str  # youtube | x | instagram | naver_blog | naver_cafe | rss
    id: str
    title: str
    text: str
    url: str
    author: str = ""
    published_at: str = ""
    metrics: dict = field(default_factory=dict)
    comments: list = field(default_factory=list)
    query: str = ""
    # Image policy: hotlink the publisher's own thumbnail (never download or
    # rehost), always render with image_credit + a link back to url.
    image_url: str = ""
    image_credit: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _get_json(url: str, headers: dict | None = None, opener=None) -> dict:
    request = urllib.request.Request(
        url, headers={"User-Agent": "webtoon-newsletter-automation/0.1", **(headers or {})}
    )
    open_fn = opener or urllib.request.urlopen
    with open_fn(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_text(url: str, opener=None) -> str:
    request = urllib.request.Request(
        url, headers={"User-Agent": "webtoon-newsletter-automation/0.1"}
    )
    open_fn = opener or urllib.request.urlopen
    with open_fn(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Set {name} in the environment (never commit it).")
    return value


def _strip_html(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


# --- YouTube (incl. Shorts) -------------------------------------------------
def youtube_search(query: str, max_results: int = 25, shorts_only: bool = True,
                   api_key: str | None = None, opener=None) -> list[SocialMention]:
    """YouTube Data API v3 search.list. Shorts = videoDuration=short (<4 min)."""
    key = api_key or _require_env("YOUTUBE_API_KEY")
    params = {
        "part": "snippet", "type": "video", "q": query,
        "maxResults": str(min(max_results, 50)), "order": "date",
        "key": key,
    }
    if shorts_only:
        params["videoDuration"] = "short"
    url = "https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(params)
    data = _get_json(url, opener=opener)
    mentions = []
    channel_ids = {}
    for item in data.get("items", []):
        video_id = item.get("id", {}).get("videoId", "")
        snippet = item.get("snippet", {})
        channel_ids[video_id] = snippet.get("channelId", "")
        mentions.append(SocialMention(
            platform="youtube", id=video_id,
            title=snippet.get("title", ""), text=snippet.get("description", ""),
            url=f"https://www.youtube.com/shorts/{video_id}" if shorts_only
                else f"https://www.youtube.com/watch?v={video_id}",
            author=snippet.get("channelTitle", ""),
            published_at=snippet.get("publishedAt", ""), query=query,
            image_url=((snippet.get("thumbnails") or {}).get("high")
                       or (snippet.get("thumbnails") or {}).get("medium")
                       or (snippet.get("thumbnails") or {}).get("default") or {}).get("url", ""),
            image_credit=f"{snippet.get('channelTitle', '')} · YouTube",
        ))
    _enrich_youtube(mentions, channel_ids, key, opener)
    return mentions


def _enrich_youtube(mentions, channel_ids, key, opener) -> None:
    """Add video + channel statistics for the verification layer (2 quota units)."""
    if not mentions:
        return
    try:
        video_url = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode({
            "part": "statistics", "id": ",".join(m.id for m in mentions), "key": key})
        stats = {i["id"]: i.get("statistics", {})
                 for i in _get_json(video_url, opener=opener).get("items", [])}
        unique_channels = sorted({c for c in channel_ids.values() if c})
        channels = {}
        if unique_channels:
            channel_url = "https://www.googleapis.com/youtube/v3/channels?" + urllib.parse.urlencode({
                "part": "statistics,snippet", "id": ",".join(unique_channels), "key": key})
            channels = {i["id"]: i for i in _get_json(channel_url, opener=opener).get("items", [])}
    except Exception:
        return  # verification still works on text signals alone
    for m in mentions:
        v = stats.get(m.id, {})
        for src, dst in (("viewCount", "view_count"), ("likeCount", "like_count"),
                         ("commentCount", "comment_count")):
            if v.get(src) is not None:
                m.metrics[dst] = int(v[src])
        channel = channels.get(channel_ids.get(m.id, ""), {})
        cstats = channel.get("statistics", {})
        if cstats.get("subscriberCount") is not None:
            m.metrics["channel_subscribers"] = int(cstats["subscriberCount"])
        if cstats.get("videoCount") is not None:
            m.metrics["channel_video_count"] = int(cstats["videoCount"])
        created = channel.get("snippet", {}).get("publishedAt")
        if created:
            m.metrics["channel_created_at"] = created


# --- X ----------------------------------------------------------------------
def x_recent_search(query: str, max_results: int = 50,
                    bearer_token: str | None = None, opener=None) -> list[SocialMention]:
    """X API v2 recent search (last 7 days, pay-per-use)."""
    token = bearer_token or _require_env("X_BEARER_TOKEN")
    params = {
        "query": query, "max_results": str(max(10, min(max_results, 100))),
        "tweet.fields": "created_at,public_metrics,author_id",
        "expansions": "author_id", "user.fields": "username",
    }
    url = "https://api.x.com/2/tweets/search/recent?" + urllib.parse.urlencode(params)
    data = _get_json(url, headers={"Authorization": f"Bearer {token}"}, opener=opener)
    users = {u["id"]: u.get("username", "") for u in data.get("includes", {}).get("users", [])}
    return [
        SocialMention(
            platform="x", id=post.get("id", ""), title="",
            text=post.get("text", ""),
            url=f"https://x.com/{users.get(post.get('author_id'), 'i')}/status/{post.get('id', '')}",
            author=users.get(post.get("author_id"), ""),
            published_at=post.get("created_at", ""),
            metrics=post.get("public_metrics", {}), query=query,
        )
        for post in data.get("data", [])
    ]


# --- Instagram ---------------------------------------------------------------
def instagram_hashtag(hashtag: str, max_results: int = 25, recent: bool = True,
                      ig_user_id: str | None = None, access_token: str | None = None,
                      opener=None) -> list[SocialMention]:
    """Instagram Graph API Hashtag Search (top_media / recent_media).

    Requires a Business/Creator account, App Review for Instagram Public
    Content Access, and counts toward 30 unique hashtags per rolling 7 days.
    """
    user_id = ig_user_id or _require_env("INSTAGRAM_USER_ID")
    token = access_token or _require_env("INSTAGRAM_ACCESS_TOKEN")
    tag = hashtag.lstrip("#")
    search_url = "https://graph.facebook.com/v21.0/ig_hashtag_search?" + urllib.parse.urlencode(
        {"user_id": user_id, "q": tag, "access_token": token})
    found = _get_json(search_url, opener=opener).get("data", [])
    if not found:
        return []
    hashtag_id = found[0]["id"]
    edge = "recent_media" if recent else "top_media"
    media_url = f"https://graph.facebook.com/v21.0/{hashtag_id}/{edge}?" + urllib.parse.urlencode({
        "user_id": user_id,
        "fields": "id,caption,media_type,permalink,timestamp,like_count,comments_count",
        "limit": str(min(max_results, 50)), "access_token": token,
    })
    data = _get_json(media_url, opener=opener)
    return [
        SocialMention(
            platform="instagram", id=item.get("id", ""), title="",
            text=item.get("caption", ""), url=item.get("permalink", ""),
            published_at=item.get("timestamp", ""),
            image_url=item.get("media_url", ""), image_credit="Instagram",
            metrics={"like_count": item.get("like_count"),
                     "comments_count": item.get("comments_count"),
                     "media_type": item.get("media_type")},
            query=f"#{tag}",
        )
        for item in data.get("data", [])
    ]


# --- Naver Blog / Cafe --------------------------------------------------------
def naver_search(query: str, corpus: str = "blog", display: int = 30,
                 opener=None) -> list[SocialMention]:
    """Naver Search API (blog | cafearticle | news | webkr).

    Prefers NAVER API HUB credentials (NAVER_API_HUB_KEY_ID / NAVER_API_HUB_KEY);
    falls back to legacy Developers Center keys (NAVER_CLIENT_ID / SECRET).
    Returns title + snippet + link only — paraphrase and link back.
    """
    if corpus not in ("blog", "cafearticle", "news", "webkr"):
        raise ValueError(f"Unsupported Naver corpus: {corpus}")
    params = {"query": query, "display": str(min(display, 100)), "sort": "date"}
    hub_id, hub_key = os.environ.get("NAVER_API_HUB_KEY_ID"), os.environ.get("NAVER_API_HUB_KEY")
    if hub_id and hub_key:
        url = (f"https://naverapihub.apigw.ntruss.com/search/v1/{corpus}?"
               + urllib.parse.urlencode(params))
        headers = {"X-NCP-APIGW-API-KEY-ID": hub_id, "X-NCP-APIGW-API-KEY": hub_key}
    else:
        url = (f"https://openapi.naver.com/v1/search/{corpus}.json?"
               + urllib.parse.urlencode(params))
        headers = {"X-Naver-Client-Id": _require_env("NAVER_CLIENT_ID"),
                   "X-Naver-Client-Secret": _require_env("NAVER_CLIENT_SECRET")}
    data = _get_json(url, headers=headers, opener=opener)
    platform = {"blog": "naver_blog", "cafearticle": "naver_cafe"}.get(corpus, f"naver_{corpus}")
    return [
        SocialMention(
            platform=platform, id=item.get("link", ""),
            title=_strip_html(item.get("title", "")),
            text=_strip_html(item.get("description", "")),
            url=item.get("link", ""),
            author=item.get("bloggername") or item.get("cafename") or "",
            published_at=item.get("postdate") or item.get("pubDate") or "",
            query=query,
        )
        for item in data.get("items", [])
    ]


# --- RSS / Atom (Naver Blog RSS, community feeds, ...) -----------------------
def rss_collect(feed_url: str, max_results: int = 50, opener=None) -> list[SocialMention]:
    """Parse an RSS 2.0 / Atom feed with the standard library.

    Works for Naver Blog RSS (https://rss.blog.naver.com/{blog_id}.xml) and
    any community that publishes a feed — the sanctioned, keyless route.
    """
    raw = _get_text(feed_url, opener=opener)
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)  # tolerate broken feeds
    root = ET.fromstring(raw)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    mentions: list[SocialMention] = []
    media_ns = {"media": "http://search.yahoo.com/mrss/"}
    for item in root.iter("item"):  # RSS 2.0
        image_url = ""
        for tag in ("media:content", "media:thumbnail"):
            el = item.find(tag, media_ns)
            if el is not None and el.get("url"):
                image_url = el.get("url"); break
        if not image_url:
            enclosure = item.find("enclosure")
            if enclosure is not None and (enclosure.get("type") or "").startswith("image"):
                image_url = enclosure.get("url", "")
        if not image_url:
            match = re.search(r'<img[^>]+src=["\']([^"\']+)', item.findtext("description") or "")
            image_url = html.unescape(match.group(1)) if match else ""
        credit = urllib.parse.urlparse(feed_url).netloc
        for child in item:
            if child.tag.rsplit("}", 1)[-1].lower() == "source" and child.text:
                credit = child.text.strip(); break
        mentions.append(SocialMention(
            platform="rss",
            id=(item.findtext("guid") or item.findtext("link") or ""),
            title=_strip_html(item.findtext("title") or ""),
            text=_strip_html(item.findtext("description") or ""),
            url=item.findtext("link") or "",
            published_at=item.findtext("pubDate") or "", query=feed_url,
            image_url=image_url, image_credit=credit,
        ))
    for entry in root.findall("atom:entry", ns):  # Atom
        link = entry.find("atom:link", ns)
        mentions.append(SocialMention(
            platform="rss",
            id=entry.findtext("atom:id", default="", namespaces=ns),
            title=_strip_html(entry.findtext("atom:title", default="", namespaces=ns)),
            text=_strip_html(entry.findtext("atom:summary", default="", namespaces=ns)),
            url=link.get("href", "") if link is not None else "",
            published_at=entry.findtext("atom:updated", default="", namespaces=ns),
            query=feed_url,
        ))
    return mentions[:max_results]


COLLECTORS = {
    "youtube": lambda q, n: youtube_search(q, max_results=n, shorts_only=True),
    "youtube_all": lambda q, n: youtube_search(q, max_results=n, shorts_only=False),
    "x": lambda q, n: x_recent_search(q, max_results=n),
    "instagram": lambda q, n: instagram_hashtag(q, max_results=n),
    "naver_blog": lambda q, n: naver_search(q, corpus="blog", display=n),
    "naver_cafe": lambda q, n: naver_search(q, corpus="cafearticle", display=n),
    "naver_news": lambda q, n: naver_search(q, corpus="news", display=n),
    "rss": lambda q, n: rss_collect(q, max_results=n),
}


def collect(platform: str, query: str, max_results: int = 30) -> list[SocialMention]:
    if platform not in COLLECTORS:
        raise ValueError(f"Unknown platform {platform!r}; choose from {sorted(COLLECTORS)}")
    return COLLECTORS[platform](query, max_results)


def aggregate_signals(mentions: list[SocialMention], titles: dict[str, list[str]]) -> dict:
    """Count mentions per webtoon title (id -> title/aliases) per platform."""
    signals: dict[str, dict] = {}
    for webtoon_id, names in titles.items():
        matched = [m for m in mentions
                   if any(name.lower() in f"{m.title} {m.text}".lower() for name in names if name)]
        by_platform: dict[str, int] = {}
        engagement = 0
        for m in matched:
            by_platform[m.platform] = by_platform.get(m.platform, 0) + 1
            for value in m.metrics.values():
                if isinstance(value, (int, float)):
                    engagement += value
        signals[webtoon_id] = {
            "mention_count": len(matched),
            "by_platform": by_platform,
            "engagement": engagement,
            # Simple, explainable buzz score; tune weights in one place.
            "social_score": round(len(matched) * 2 + min(engagement, 5000) / 100, 1),
        }
    return signals


def mentions_to_reviews(mentions: list[SocialMention], titles: dict[str, list[str]]) -> list[dict]:
    """Turn matched mentions into review records for the existing pipeline."""
    reviews = []
    for webtoon_id, names in titles.items():
        for m in mentions:
            if any(name.lower() in f"{m.title} {m.text}".lower() for name in names if name):
                reviews.append({
                    "webtoon_id": webtoon_id,
                    "text": f"{m.title} {m.text}".strip()[:500],
                    "date": m.published_at,
                    "source": m.platform,
                })
    return reviews
