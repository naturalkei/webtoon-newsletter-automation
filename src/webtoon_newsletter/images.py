"""Image research: find a usable, attributed image per topic.

Sources, in order (all official APIs, no scraping):
1. Google Custom Search JSON API image search (GOOGLE_CSE_KEY + GOOGLE_CSE_CX)
2. Openverse (Creative Commons images, attribution required)
3. Wikimedia Commons (free-licensed media)
Fallback is the generated sample cover. Every result carries creator,
license and source-page URL so the site can credit it visibly.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

UA = {"User-Agent": "webtoon-newsletter-automation/1.0 (image research; attribution shown)"}

GENRE_QUERY = {
    "comedy mystery": "elderly woman detective illustration",
    "slice of life": "rainy city office window illustration",
    "fantasy romance": "moonlit bakery illustration",
    "sci-fi action": "space academy students illustration",
    "martial arts drama": "swordsman illustration",
    "comedy fantasy": "villain castle illustration",
    "thriller": "deep sea radio station illustration",
    "wholesome fantasy": "dragon cafe illustration",
}


STOP = {"illustration", "the", "a", "of", "and"}


def relevance(query, candidate_text):
    """Token overlap between query and candidate title/tags, 0..1.

    An irrelevant image is worse than none: callers reject below threshold.
    """
    q = {t for t in re.findall(r"[a-z]+", query.lower()) if t not in STOP}
    c = set(re.findall(r"[a-z]+", (candidate_text or "").lower()))
    if not q:
        return 0.0
    score = len(q & c) / len(q)
    if c & {"illustration", "comic", "manga", "anime", "cartoon", "drawing"}:
        score += 0.25
    if c & {"archive", "archives", "museum", "photograph", "photo", "magazine"}:
        score -= 0.35
    return score


MIN_RELEVANCE = 0.5


def is_certain_match(title, candidate_text):
    """Only accept an image we are sure depicts this exact work.

    Requires every significant title token in the candidate title/tags AND
    a webtoon/comic context word. Genre-similar images never pass.
    """
    title_tokens = {t for t in re.findall(r"[a-z0-9]+", title.lower())
                    if t not in STOP and len(t) > 2}
    cand = set(re.findall(r"[a-z0-9]+", (candidate_text or "").lower()))
    if not title_tokens or not title_tokens.issubset(cand):
        return False
    return bool(cand & {"webtoon", "manhwa", "manhua", "comic", "manga", "novel", "cover"})


def _get_json(url, opener=None, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "ignore"))


def google_image_search(query, opener=None, title=""):
    key, cx = os.environ.get("GOOGLE_CSE_KEY"), os.environ.get("GOOGLE_CSE_CX")
    if not (key and cx):
        return None
    params = urllib.parse.urlencode({
        "key": key, "cx": cx, "q": query, "searchType": "image",
        "num": 5, "safe": "active", "rights": "cc_publicdomain,cc_attribute,cc_sharealike"})
    data = _get_json(f"https://www.googleapis.com/customsearch/v1?{params}", opener)
    for item in data.get("items", []):
        if item.get("link") and is_certain_match(title, f"{item.get('title','')} {item.get('snippet','')}"):
            return {"image_url": item["link"], "source_url": item.get("image", {}).get("contextLink", ""),
                    "credit": item.get("displayLink", "Google Images"), "license": "see source",
                    "provider": "google"}
    return None


def openverse_search(query, opener=None, title=""):
    params = urllib.parse.urlencode({"q": query, "page_size": 5, "license_type": "all",
                                     "filter_dead": "false", "mature": "false"})
    data = _get_json(f"https://api.openverse.org/v1/images/?{params}", opener)
    for item in data.get("results", []):
        tags = " ".join(t.get("name", "") for t in item.get("tags") or [])
        if item.get("url") and item.get("width", 0) >= 400 and \
                is_certain_match(title, f"{item.get('title','')} {tags}"):
            return {"image_url": item["url"], "source_url": item.get("foreign_landing_url", ""),
                    "credit": item.get("creator") or "Openverse",
                    "license": f"CC {item.get('license', '').upper()} {item.get('license_version', '')}".strip(),
                    "provider": "openverse"}
    return None


def wikimedia_search(query, opener=None, title=""):
    params = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": 5, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": 800, "format": "json"})
    data = _get_json(f"https://commons.wikimedia.org/w/api.php?{params}", opener)
    pages = (data.get("query") or {}).get("pages") or {}
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()
        if info.get("thumburl") and is_certain_match(title, page.get("title", "")):
            return {"image_url": info["thumburl"], "source_url": info.get("descriptionurl", ""),
                    "credit": (artist.split("\n")[0][:60] or "Wikimedia Commons"),
                    "license": (meta.get("LicenseShortName") or {}).get("value", "free license"),
                    "provider": "wikimedia"}
    return None


def research_image(title, genre, opener=None):
    query = GENRE_QUERY.get((genre or "").lower()) or f"{title} illustration"
    queries = [f"{title} webtoon cover", f"{title} manhwa"]
    for q in queries:
        for finder in (google_image_search, openverse_search, wikimedia_search):
            for attempt in range(2):
                try:
                    found = finder(q, opener, title=title)
                except Exception:
                    found = None
                if found:
                    return {**found, "query": q}
    return None


def research_covers(webtoons, opener=None):
    """webtoons: iterable of objects/dicts with id, title, genre."""
    out = {}
    for w in webtoons:
        wid = w["id"] if isinstance(w, dict) else w.id
        title = w["title"] if isinstance(w, dict) else w.title
        genre = w["genre"] if isinstance(w, dict) else w.genre
        found = research_image(title, genre, opener)
        if found:
            out[wid] = found
    return out
