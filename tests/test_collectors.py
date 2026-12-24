import io
import json
import os
import unittest
from unittest.mock import patch

from webtoon_newsletter.collectors import (
    SocialMention,
    aggregate_signals,
    instagram_hashtag,
    mentions_to_reviews,
    naver_search,
    rss_collect,
    x_recent_search,
    youtube_search,
)


def fake_opener(payloads):
    """Return an opener serving queued JSON/text payloads in order."""
    queue = list(payloads)

    def opener(request, timeout=30):
        body = queue.pop(0)
        if not isinstance(body, (bytes, str)):
            body = json.dumps(body)
        if isinstance(body, str):
            body = body.encode()
        return io.BytesIO(body)

    return opener


class CollectorTests(unittest.TestCase):
    def test_youtube_shorts(self):
        payload = {"items": [{"id": {"videoId": "abc"},
                              "snippet": {"title": "Grandma Detective Club edit",
                                          "description": "funny",
                                          "channelTitle": "chan",
                                          "publishedAt": "2026-12-24T00:00:00Z"}}]}
        mentions = youtube_search("webtoon", api_key="k", opener=fake_opener([payload]))
        self.assertEqual(mentions[0].platform, "youtube")
        self.assertEqual(mentions[0].url, "https://www.youtube.com/shorts/abc")

    def test_x_recent_search(self):
        payload = {"data": [{"id": "1", "text": "달빛 베이커리 꿀잼", "author_id": "9",
                             "created_at": "2026-12-24T00:00:00Z",
                             "public_metrics": {"like_count": 10}}],
                   "includes": {"users": [{"id": "9", "username": "reader"}]}}
        mentions = x_recent_search("웹툰", bearer_token="t", opener=fake_opener([payload]))
        self.assertEqual(mentions[0].author, "reader")
        self.assertIn("/status/1", mentions[0].url)

    def test_instagram_hashtag_two_step(self):
        payloads = [{"data": [{"id": "tag1"}]},
                    {"data": [{"id": "m1", "caption": "#웹툰 추천", "permalink": "https://ig/p/1",
                               "timestamp": "2026-12-24T00:00:00Z", "like_count": 5,
                               "comments_count": 2, "media_type": "VIDEO"}]}]
        mentions = instagram_hashtag("웹툰", ig_user_id="u", access_token="t",
                                     opener=fake_opener(payloads))
        self.assertEqual(mentions[0].platform, "instagram")
        self.assertEqual(mentions[0].metrics["like_count"], 5)

    def test_naver_blog_legacy_keys(self):
        payload = {"items": [{"title": "<b>할머니 탐정단</b> 후기", "description": "웃겼어요",
                              "link": "https://blog.naver.com/x/1",
                              "bloggername": "독자", "postdate": "20261224"}]}
        with patch.dict(os.environ, {"NAVER_CLIENT_ID": "id", "NAVER_CLIENT_SECRET": "s"},
                        clear=False):
            os.environ.pop("NAVER_API_HUB_KEY_ID", None)
            os.environ.pop("NAVER_API_HUB_KEY", None)
            mentions = naver_search("할머니 탐정단", opener=fake_opener([payload]))
        self.assertEqual(mentions[0].title, "할머니 탐정단 후기")
        self.assertEqual(mentions[0].platform, "naver_blog")

    def test_rss(self):
        feed = """<?xml version="1.0"?><rss><channel>
        <item><title>심해 라디오 리뷰</title><description>소름</description>
        <link>https://example.com/1</link><guid>g1</guid>
        <pubDate>Wed, 24 Dec 2026 00:00:00 +0900</pubDate></item>
        </channel></rss>"""
        mentions = rss_collect("https://rss.blog.naver.com/example.xml",
                               opener=fake_opener([feed]))
        self.assertEqual(mentions[0].title, "심해 라디오 리뷰")

    def test_aggregate_and_reviews(self):
        mentions = [
            SocialMention("youtube", "1", "Grandma Detective Club", "funny", "u",
                          metrics={"like_count": 100}),
            SocialMention("x", "2", "", "할머니 탐정단 최고", "u"),
            SocialMention("rss", "3", "unrelated", "nothing", "u"),
        ]
        titles = {"grandma-detective": ["Grandma Detective Club", "할머니 탐정단"]}
        signals = aggregate_signals(mentions, titles)
        self.assertEqual(signals["grandma-detective"]["mention_count"], 2)
        self.assertEqual(signals["grandma-detective"]["by_platform"]["youtube"], 1)
        reviews = mentions_to_reviews(mentions, titles)
        self.assertEqual(len(reviews), 2)
        self.assertEqual(reviews[0]["webtoon_id"], "grandma-detective")


if __name__ == "__main__":
    unittest.main()
