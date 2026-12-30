import unittest

from webtoon_newsletter.buzz import buzz_ranking

REG = [
    {"id": "a", "title": "투신전생기", "aliases": ["투신전생기"], "creator": "청담",
     "publisher": "네이버웹툰", "platform": "네이버웹툰", "genre": "액션", "source": "x"},
    {"id": "b", "title": "미확인작", "aliases": ["미확인작"], "creator": "",
     "publisher": "", "platform": "", "genre": "", "source": ""},
]


class BuzzTest(unittest.TestCase):
    def test_only_attributable_mentioned_works_carded(self):
        mentions = [
            {"title": "투신전생기 시즌3 복귀", "platform": "rss", "author": "A",
             "verification": {"trust_score": 80}},
            {"title": "미확인작 화제", "platform": "rss", "author": "B",
             "verification": {"trust_score": 90}},
        ]
        cards = buzz_ranking(mentions, REG)
        self.assertEqual([c["id"] for c in cards], ["a"])
        self.assertGreater(cards[0]["buzz_score"], 0)


if __name__ == "__main__":
    unittest.main()
