"""Tests for SVG chart generators."""

from __future__ import annotations

import unittest

from queryargus.cli._charts import (
    render_donut_chart,
    render_horizontal_bar_chart,
    render_stacked_bar_chart,
)


class DonutChartTests(unittest.TestCase):
    def test_renders_svg_with_data(self) -> None:
        svg = render_donut_chart(manual=10, inferred=5, unscoped=3)
        self.assertIn("<svg", svg)
        self.assertIn("</svg>", svg)
        self.assertIn("path", svg)
        self.assertIn("scoped", svg)

    def test_shows_percentage(self) -> None:
        svg = render_donut_chart(manual=8, inferred=2, unscoped=0)
        self.assertIn("100.0%", svg)

    def test_empty_data(self) -> None:
        svg = render_donut_chart(manual=0, inferred=0, unscoped=0)
        self.assertIn("No queries captured", svg)

    def test_only_unscoped(self) -> None:
        svg = render_donut_chart(manual=0, inferred=0, unscoped=5)
        self.assertIn("0.0%", svg)


class HorizontalBarChartTests(unittest.TestCase):
    def test_renders_with_items(self) -> None:
        items = [
            {
                "fingerprint": "select ? from users",
                "total_duration_ms": 120.5,
                "share_of_total_sql_ms": 45.0,
            },
            {
                "fingerprint": "select ? from products",
                "total_duration_ms": 80.0,
                "share_of_total_sql_ms": 30.0,
            },
        ]
        svg = render_horizontal_bar_chart(items)
        self.assertIn("<svg", svg)
        self.assertIn("rect", svg)
        self.assertIn("120.5 ms", svg)

    def test_empty_items(self) -> None:
        svg = render_horizontal_bar_chart([])
        self.assertIn("No data", svg)

    def test_limits_to_max_bars(self) -> None:
        items = [{"fingerprint": f"q{i}", "total_duration_ms": i * 10.0} for i in range(20)]
        svg = render_horizontal_bar_chart(items, max_bars=3)
        self.assertEqual(svg.count('fill="var(--accent'), 3)  # one accent rect per bar


class StackedBarChartTests(unittest.TestCase):
    def test_renders_with_items(self) -> None:
        items = [
            {
                "name": "GET /users",
                "query_count": 10,
                "manual_queries": 5,
                "inferred_queries": 3,
                "unscoped_queries": 2,
            },
        ]
        svg = render_stacked_bar_chart(items)
        self.assertIn("<svg", svg)
        self.assertIn("Scoped: 8", svg)
        self.assertIn("Unscoped: 2", svg)

    def test_empty_items(self) -> None:
        svg = render_stacked_bar_chart([])
        self.assertIn("No entrypoints", svg)


if __name__ == "__main__":
    unittest.main()
