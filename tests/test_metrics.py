import unittest

from skyfish import metrics


def touch(token, sent_at, lever="urgency", channel="email", reported_at=None):
    return {
        "token": token,
        "sent_at": sent_at,
        "reported_at": reported_at,
        "lever": lever,
        "channel": channel,
    }


class ComputeTests(unittest.TestCase):
    def test_rates_and_median_timing(self):
        touches = [
            touch("a", "2026-12-04T09:00:00+00:00"),
            touch("b", "2026-12-04T09:00:00+00:00", lever="authority"),
            touch("c", "2026-12-04T09:00:00+00:00"),
            touch("d", "2026-12-04T09:00:00+00:00"),
        ]
        events = [
            {"token": "a", "kind": "open", "at": "2026-12-04T09:00:30+00:00"},
            {"token": "a", "kind": "click", "at": "2026-12-04T09:01:00+00:00"},
            {"token": "a", "kind": "click", "at": "2026-12-04T09:05:00+00:00"},
            {"token": "b", "kind": "click", "at": "2026-12-04T09:03:00+00:00"},
            {"token": "b", "kind": "submit", "at": "2026-12-04T09:04:00+00:00"},
            {"token": "b", "kind": "report", "at": "2026-12-04T09:12:00+00:00"},
        ]
        firsts = metrics.first_events(events)
        rates = metrics.compute(touches, firsts)

        self.assertEqual(rates.sent, 4)
        self.assertEqual(rates.opened, 1)
        self.assertEqual(rates.clicked, 2)
        self.assertEqual(rates.submitted, 1)
        self.assertEqual(rates.reported, 1)
        self.assertAlmostEqual(rates.click_rate, 0.5)
        self.assertAlmostEqual(rates.report_rate, 0.25)
        # repeat clicks must not move the median: first click is what counts,
        # so the pair is +60 s and +180 s -> median 120 s
        self.assertEqual(rates.median_click_s, 120.0)
        self.assertEqual(rates.median_report_s, 720.0)

    def test_reported_at_counts_without_event(self):
        touches = [touch("a", "2026-12-04T09:00:00+00:00", reported_at="2026-12-04T09:20:00+00:00")]
        rates = metrics.compute(touches, {})
        self.assertEqual(rates.reported, 1)
        self.assertEqual(rates.median_report_s, 1200.0)

    def test_empty_campaign_is_zero_not_division_error(self):
        rates = metrics.compute([], {})
        self.assertEqual(rates.sent, 0)
        self.assertEqual(rates.click_rate, 0.0)
        self.assertIsNone(rates.median_click_s)

    def test_naive_timestamps_are_treated_as_utc(self):
        touches = [touch("a", "2026-12-04T09:00:00")]
        events = [{"token": "a", "kind": "click", "at": "2026-12-04T09:00:45"}]
        rates = metrics.compute(touches, metrics.first_events(events))
        self.assertEqual(rates.median_click_s, 45.0)

    def test_breakdown_groups_independently(self):
        touches = [
            touch("a", "2026-12-04T09:00:00+00:00", lever="urgency"),
            touch("b", "2026-12-04T09:00:00+00:00", lever="authority"),
        ]
        events = [{"token": "a", "kind": "click", "at": "2026-12-04T09:01:00+00:00"}]
        groups = metrics.breakdown(touches, metrics.first_events(events), "lever")
        self.assertEqual(set(groups), {"authority", "urgency"})
        self.assertEqual(groups["urgency"].clicked, 1)
        self.assertEqual(groups["authority"].clicked, 0)


if __name__ == "__main__":
    unittest.main()
