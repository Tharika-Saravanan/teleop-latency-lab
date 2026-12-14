"""Unit tests for the pure-Python logic. Run without ROS:  python3 -m unittest discover -s test"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from teleop_latency_lab.core import (  # noqa: E402
    SUMMARY_FIELDS,
    DelayQueue,
    deadman_expired,
    is_dropped,
    key_to_velocity,
    link_delay_s,
    summarize,
    summary_row,
)


class DelayQueueTests(unittest.TestCase):
    def test_items_are_released_in_time_order(self):
        queue = DelayQueue()
        queue.push(3.0, "c")
        queue.push(1.0, "a")
        queue.push(2.0, "b")
        self.assertEqual(queue.pop_ready(2.5), ["a", "b"])
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue.pop_ready(10.0), ["c"])

    def test_nothing_ready_before_release_time(self):
        queue = DelayQueue()
        queue.push(5.0, "x")
        self.assertEqual(queue.pop_ready(4.9), [])

    def test_equal_times_keep_insertion_order(self):
        queue = DelayQueue()
        for item in ["first", "second", "third"]:
            queue.push(1.0, item)
        self.assertEqual(queue.pop_ready(1.0), ["first", "second", "third"])


class LinkTests(unittest.TestCase):
    def test_delay_without_jitter_is_exact(self):
        self.assertAlmostEqual(link_delay_s(100.0, 0.0, random.Random(1)), 0.1)

    def test_delay_with_jitter_stays_in_range(self):
        rng = random.Random(1)
        for _ in range(1000):
            delay = link_delay_s(100.0, 30.0, rng)
            self.assertTrue(0.07 <= delay <= 0.13)

    def test_delay_never_negative(self):
        rng = random.Random(1)
        for _ in range(1000):
            self.assertGreaterEqual(link_delay_s(10.0, 50.0, rng), 0.0)

    def test_zero_loss_never_drops(self):
        rng = random.Random(1)
        self.assertFalse(any(is_dropped(0.0, rng) for _ in range(1000)))

    def test_full_loss_always_drops(self):
        rng = random.Random(1)
        self.assertTrue(all(is_dropped(100.0, rng) for _ in range(1000)))

    def test_loss_rate_is_close_to_requested(self):
        rng = random.Random(7)
        drops = sum(is_dropped(20.0, rng) for _ in range(20000))
        self.assertAlmostEqual(drops / 20000, 0.20, delta=0.02)


class SafetyAndInputTests(unittest.TestCase):
    def test_deadman_not_expired_before_any_command(self):
        self.assertFalse(deadman_expired(10.0, None, 0.5))

    def test_deadman_expires_after_timeout(self):
        self.assertFalse(deadman_expired(10.4, 10.0, 0.5))
        self.assertTrue(deadman_expired(10.6, 10.0, 0.5))

    def test_key_mapping(self):
        self.assertEqual(key_to_velocity("w", 2.0, 1.0), (2.0, 0.0))
        self.assertEqual(key_to_velocity("s", 2.0, 1.0), (-2.0, 0.0))
        self.assertEqual(key_to_velocity("a", 2.0, 1.5), (0.0, 1.5))
        self.assertEqual(key_to_velocity("d", 2.0, 1.5), (0.0, -1.5))
        self.assertEqual(key_to_velocity(" ", 2.0, 1.5), (0.0, 0.0))
        self.assertIsNone(key_to_velocity("x", 2.0, 1.5))


class SummaryTests(unittest.TestCase):
    def test_known_values(self):
        stats = summarize([10.0, 20.0, 30.0, 40.0, 50.0], sent=6)
        self.assertEqual(stats["sent"], 6)
        self.assertEqual(stats["acked"], 5)
        self.assertEqual(stats["lost"], 1)
        self.assertAlmostEqual(stats["loss_pct"], 100.0 / 6)
        self.assertAlmostEqual(stats["mean_ms"], 30.0)
        self.assertAlmostEqual(stats["median_ms"], 30.0)
        self.assertEqual(stats["p95_ms"], 50.0)
        self.assertEqual(stats["max_ms"], 50.0)

    def test_p95_nearest_rank_on_100_values(self):
        stats = summarize([float(i) for i in range(1, 101)], sent=100)
        self.assertEqual(stats["p95_ms"], 95.0)

    def test_no_acks(self):
        stats = summarize([], sent=10)
        self.assertEqual(stats["lost"], 10)
        self.assertEqual(stats["loss_pct"], 100.0)
        self.assertIsNone(stats["mean_ms"])

    def test_nothing_sent(self):
        stats = summarize([], sent=0)
        self.assertEqual(stats["loss_pct"], 0.0)

    def test_summary_row_matches_header(self):
        row = summary_row("demo", summarize([10.0, 20.0], sent=2))
        self.assertEqual(len(row), len(SUMMARY_FIELDS))
        self.assertEqual(row[0], "demo")
        self.assertEqual(row[5], "15.00")

    def test_summary_row_blank_for_missing_values(self):
        row = summary_row("empty", summarize([], sent=3))
        self.assertEqual(row[5:], ["", "", "", ""])


if __name__ == "__main__":
    unittest.main()
