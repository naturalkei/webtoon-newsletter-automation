import unittest

from webtoon_newsletter.analysis import analyze, evidence_grade


class AnalysisTest(unittest.TestCase):
    def test_entities_genres_and_brief(self):
        items = [
            {"title": "카카오엔터 웹소설 사업 재편", "summary": "픽코마 통합", "platform": "rss",
             "author": "A", "verification": {"trust_score": 80}},
            {"title": "로판 계약결혼 웹소설 추천", "summary": "", "platform": "youtube",
             "author": "B", "verification": {"trust_score": 65}},
        ]
        themes = [{"name": "플랫폼·사업 재편", "count": 1, "titles": ["카카오엔터 웹소설 사업 재편"]}]
        result = analyze(items, themes)
        names = [e["name"] for e in result["entities"]]
        self.assertIn("카카오엔터", names)
        self.assertEqual(result["genres"][0]["name"], "로맨스판타지")
        self.assertTrue(result["brief"])
        self.assertTrue(result["watchlist"])

    def test_evidence_grade(self):
        strong = {"platform": "rss", "summary": "x" * 400,
                  "verification": {"trust_score": 90}}
        weak = {"platform": "youtube", "summary": "",
                "verification": {"trust_score": 30}}
        self.assertEqual(evidence_grade(strong, True), "A")
        self.assertEqual(evidence_grade(weak, False), "C")


if __name__ == "__main__":
    unittest.main()
