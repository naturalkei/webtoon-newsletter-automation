import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from webtoon_newsletter.editorial import select_with_cooldown


def items(n):
    return [SimpleNamespace(webtoon=SimpleNamespace(id=f"w{i}")) for i in range(n)]


class CooldownTest(unittest.TestCase):
    def test_recently_featured_replaced_by_next_titles(self):
        today = date(2026, 12, 28)
        history = {f"w{i}": (today - timedelta(days=3)).isoformat() for i in range(5)}
        picked = select_with_cooldown(items(20), history, today, top_n=5)
        self.assertEqual([p.webtoon.id for p in picked], ["w5", "w6", "w7", "w8", "w9"])

    def test_title_returns_after_a_month(self):
        today = date(2026, 12, 28)
        history = {"w0": (today - timedelta(days=31)).isoformat(),
                   "w1": (today - timedelta(days=30)).isoformat()}
        picked = select_with_cooldown(items(20), history, today, top_n=5)
        ids = [p.webtoon.id for p in picked]
        self.assertIn("w0", ids)
        self.assertNotIn("w1", ids)

    def test_small_pool_fills_with_least_recent(self):
        today = date(2026, 12, 28)
        history = {f"w{i}": (today - timedelta(days=i + 1)).isoformat() for i in range(8)}
        picked = select_with_cooldown(items(8), history, today, top_n=5)
        self.assertEqual(len(picked), 5)
        self.assertEqual(picked[0].webtoon.id, "w7")


if __name__ == "__main__":
    unittest.main()


class AttributionGateTest(unittest.TestCase):
    def test_unclear_author_publisher_or_platform_excluded(self):
        from webtoon_newsletter.editorial import attributable_only

        def w(creator="작가", publisher="출판사", platform="플랫폼"):
            return SimpleNamespace(creator=creator, publisher=publisher, platform=platform)

        pool = [w(), w(creator=""), w(publisher="미상"), w(platform="unknown"), w(creator="  ")]
        self.assertEqual(len(attributable_only(pool)), 1)
