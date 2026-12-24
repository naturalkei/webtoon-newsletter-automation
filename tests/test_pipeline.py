import tempfile
import unittest
from pathlib import Path

from webtoon_newsletter.ingest import normalize_reviews, normalize_webtoons
from webtoon_newsletter.models import Review, Webtoon
from webtoon_newsletter.pipeline import run_pipeline
from webtoon_newsletter.reviews import analyze_reviews
from webtoon_newsletter.scoring import trend_score

ROOT = Path(__file__).resolve().parents[1]


class PipelineTests(unittest.TestCase):
    def test_dedupe_and_number_parsing(self):
        items = normalize_webtoons([
            {"id": "a", "title": "Alpha", "rank": 5, "views": "1.2m"},
            {"id": "a", "title": "Alpha", "rank": 3, "views": "130만"},
            {"title": "Beta", "creator": "Kim", "rank": 2},
        ])
        self.assertEqual(len(items), 2)
        alpha = next(i for i in items if i.id == "a")
        self.assertEqual(alpha.rank, 3)
        self.assertEqual(alpha.views, 1_300_000)

    def test_trend_score_rewards_rising_title(self):
        rising = Webtoon(id="r", title="Rising", rank=2, previous_rank=10,
                         views=200, previous_views=100, likes=80, previous_likes=40,
                         comments=50, previous_comments=20)
        falling = Webtoon(id="f", title="Falling", rank=9, previous_rank=3,
                          views=90, previous_views=100, likes=30, previous_likes=40,
                          comments=10, previous_comments=20)
        self.assertGreater(trend_score(rising)[0], trend_score(falling)[0])
        self.assertTrue(any("Up 8 places" in r for r in trend_score(rising)[1]))

    def test_review_analysis_korean_and_english(self):
        analysis = analyze_reviews([
            Review("x", "Beautiful artwork, heartwarming and funny. I recommend it.", 5),
            Review("x", "그림이 예쁘고 감동적이라 힐링됐어요. 추천합니다.", 5),
            Review("x", "A little slow, but the characters are great.", 4),
        ])
        self.assertGreater(analysis.sentiment_score, 0)
        self.assertTrue(analysis.themes)
        self.assertTrue(analysis.keywords)

    def test_review_dedupe(self):
        reviews = normalize_reviews([
            {"webtoon_id": "x", "text": "Great!"},
            {"webtoon_id": "x", "text": "Great!"},
        ])
        self.assertEqual(len(reviews), 1)

    def test_sample_pipeline_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_pipeline(
                ROOT / "data/sample_webtoons.json",
                ROOT / "data/sample_reviews.json",
                ROOT / "config.example.json",
                issue_date="2026-12-24",
                output_dir=tmp,
            )
            markdown = Path(result["markdown"]).read_text(encoding="utf-8")
            html = Path(result["html"]).read_text(encoding="utf-8")
            self.assertEqual(result["items"], 5)
            self.assertIn("Why it is rising", markdown)
            self.assertIn("What readers are saying", markdown)
            self.assertIn("fictional sample", markdown)
            self.assertIn("Rising Webtoons Daily", html)


if __name__ == "__main__":
    unittest.main()
