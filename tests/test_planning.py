import unittest

from webtoon_newsletter.planning import build_post_plan, is_webnovel_mention, split_mentions


class PlanningTest(unittest.TestCase):
    def test_webnovel_classification(self):
        self.assertTrue(is_webnovel_mention({"title": "웹소설 추천 TOP5"}))
        self.assertFalse(is_webnovel_mention({"title": "웹툰 추천 TOP5"}))
        toon, novel = split_mentions([{"title": "웹툰"}, {"title": "웹소설 연재"}])
        self.assertEqual((len(toon), len(novel)), (1, 1))

    def test_post_plan_from_themes(self):
        report = {"themes": [{"name": "플랫폼·사업 재편", "count": 8, "titles": ["a", "b"]}]}
        plans = build_post_plan(report, lang="ko")
        self.assertEqual(len(plans), 1)
        self.assertIn("플랫폼·사업 재편", plans[0]["title"])
        self.assertTrue(plans[0]["outline"])


if __name__ == "__main__":
    unittest.main()
