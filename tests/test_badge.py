"""Tests for the badge SVG generator."""

from __future__ import annotations

import unittest

from queryargus.cli.badge import render_badge, render_n_plus_one_badge


class BadgeTests(unittest.TestCase):
    def test_green_badge_high_coverage(self) -> None:
        summary = {"total_queries": 100, "manual_queries": 70, "inferred_queries": 15}
        svg = render_badge(summary)
        self.assertIn("#4c1", svg)
        self.assertIn("85.0%", svg)
        self.assertIn("QueryArgus coverage", svg)

    def test_yellow_badge_medium_coverage(self) -> None:
        summary = {"total_queries": 100, "manual_queries": 40, "inferred_queries": 20}
        svg = render_badge(summary)
        self.assertIn("#dfb317", svg)
        self.assertIn("60.0%", svg)

    def test_red_badge_low_coverage(self) -> None:
        summary = {"total_queries": 100, "manual_queries": 10, "inferred_queries": 10}
        svg = render_badge(summary)
        self.assertIn("#e05d44", svg)
        self.assertIn("20.0%", svg)

    def test_zero_queries(self) -> None:
        summary = {"total_queries": 0, "manual_queries": 0, "inferred_queries": 0}
        svg = render_badge(summary)
        self.assertIn("0%", svg)

    def test_n_plus_one_badge_clean(self) -> None:
        summary = {"n_plus_one_sequences": []}
        svg = render_n_plus_one_badge(summary)
        self.assertIn("#4c1", svg)
        self.assertIn("0", svg)

    def test_n_plus_one_badge_with_issues(self) -> None:
        summary = {"n_plus_one_sequences": [{"fp": "a"}, {"fp": "b"}]}
        svg = render_n_plus_one_badge(summary)
        self.assertIn("#e05d44", svg)
        self.assertIn("2", svg)


if __name__ == "__main__":
    unittest.main()
