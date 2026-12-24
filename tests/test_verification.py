import unittest

from webtoon_newsletter.verification import publishable, verify_mention, verify_mentions


def mention(**kw):
    base = {"platform": "youtube", "id": "1", "title": "스위트홈 웹툰 리뷰",
            "text": "아파트 생존 공포", "url": "https://youtube.com/shorts/1",
            "author": "채널", "published_at": "", "metrics": {}, "query": "웹툰"}
    base.update(kw)
    return base


class VerificationTests(unittest.TestCase):
    def test_spam_flagged(self):
        m = mention(title="충격! 웹툰으로 월 500만원 버는 법 텔레그램으로 오세요",
                    text="프로필 링크 클릭 https://bit.ly/x")
        result = verify_mention(m)
        self.assertEqual(result["verdict"], "flagged")
        self.assertTrue(any(f.startswith("spam:") for f in result["flags"]))

    def test_ai_automation_penalized(self):
        m = mention(title="AI 자동 생성 웹툰 뉴스", text="이 영상은 AI로 만든 콘텐츠입니다")
        result = verify_mention(m)
        self.assertTrue(any("ai-automation" in f for f in result["flags"]))
        self.assertLess(result["trust_score"], 70)

    def test_established_channel_verified_with_corroboration(self):
        m = mention(metrics={"channel_subscribers": 500000, "view_count": 100000,
                             "like_count": 5000, "comment_count": 300})
        result = verify_mention(m, corroborating_texts=[
            "스위트홈 웹툰 시즌 소식", "스위트홈 아파트 웹툰 화제"])
        self.assertEqual(result["verdict"], "verified")

    def test_high_impact_claim_without_corroboration(self):
        m = mention(title="유명 웹툰 작가 사망 속보")
        result = verify_mention(m, corroborating_texts=[])
        self.assertTrue(any("fact-check" in f for f in result["flags"]))

    def test_suspicious_engagement(self):
        m = mention(metrics={"view_count": 1000, "like_count": 900})
        result = verify_mention(m)
        self.assertTrue(any("like/view" in f for f in result["flags"]))

    def test_publishable_filters_flagged(self):
        mentions = verify_mentions([
            mention(id="ok", metrics={"channel_subscribers": 200000,
                                      "view_count": 50000, "like_count": 2000}),
            mention(id="spam", author="스팸채널",
                    title="무료 코인 텔레그램 오픈채팅 돈 버는 법"),
        ])
        kept = publishable(mentions)
        self.assertEqual([m["id"] for m in kept], ["ok"])


if __name__ == "__main__":
    unittest.main()
