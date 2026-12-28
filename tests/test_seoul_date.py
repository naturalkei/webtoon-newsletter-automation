import unittest
from datetime import datetime, timezone

from webtoon_newsletter.pipeline import seoul_today


class SeoulTodayTests(unittest.TestCase):
    def test_utc_evening_is_next_day_in_seoul(self):
        # 23:30 UTC on Dec 27 is 08:30 KST on Dec 28: the daily schedule slot.
        now = datetime(2026, 12, 27, 23, 30, tzinfo=timezone.utc)
        self.assertEqual(seoul_today(now).isoformat(), "2026-12-28")

    def test_utc_morning_is_same_day_in_seoul(self):
        now = datetime(2026, 12, 28, 3, 0, tzinfo=timezone.utc)
        self.assertEqual(seoul_today(now).isoformat(), "2026-12-28")


if __name__ == "__main__":
    unittest.main()
