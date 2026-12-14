from datetime import datetime, timezone
from unittest import TestCase

from app.routers.v1.linkedin_rate_limits import madrid_day_bounds_utc


class MadridDayBoundsTest(TestCase):
    def test_winter_cet_is_utc_plus_one(self):
        start, end = madrid_day_bounds_utc(datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc))
        self.assertEqual(start.isoformat(), "2026-12-13T23:00:00+00:00")
        self.assertEqual(end.isoformat(), "2026-12-14T23:00:00+00:00")

    def test_summer_cest_is_utc_plus_two(self):
        start, end = madrid_day_bounds_utc(datetime(2026, 7, 14, 12, 0, tzinfo=timezone.utc))
        self.assertEqual(start.isoformat(), "2026-07-13T22:00:00+00:00")
        self.assertEqual(end.isoformat(), "2026-07-14T22:00:00+00:00")

    def test_naive_and_late_evening_utc_rollover(self):
        # 23:30 UTC on Dec 14 is already Dec 15 at 00:30 in Madrid (CET).
        start, end = madrid_day_bounds_utc(datetime(2026, 12, 14, 23, 30))
        self.assertEqual(start.isoformat(), "2026-12-14T23:00:00+00:00")
        self.assertEqual(end.isoformat(), "2026-12-15T23:00:00+00:00")

    def test_dst_transitions_have_23_and_25_hours(self):
        spring_start, spring_end = madrid_day_bounds_utc(datetime(2026, 3, 29, 12, 0, tzinfo=timezone.utc))
        self.assertEqual((spring_end - spring_start).total_seconds(), 23 * 3600)
        autumn_start, autumn_end = madrid_day_bounds_utc(datetime(2026, 10, 25, 12, 0, tzinfo=timezone.utc))
        self.assertEqual((autumn_end - autumn_start).total_seconds(), 25 * 3600)


if __name__ == "__main__":
    import unittest
    unittest.main()
