"""Tests for the markdown summary generator."""

from __future__ import annotations

import unittest

from queryargus.cli.summary import render_summary


class SummaryTests(unittest.TestCase):
    def test_renders_markdown_table(self) -> None:
        summary = {
            "trace_count": 5,
            "total_queries": 100,
            "manual_queries": 60,
            "inferred_queries": 20,
            "unscoped_queries": 20,
            "n_plus_one_sequences": [],
            "adapters": ["sqlalchemy"],
            "total_sql_duration_ms": 456.78,
            "entrypoint_coverage": [],
        }
        md = render_summary(summary)
        self.assertIn("## QueryArgus Report", md)
        self.assertIn("| Total Queries | 100 |", md)
        self.assertIn("80.0%", md)
        self.assertIn("**Status**: OK", md)

    def test_warns_on_low_coverage(self) -> None:
        summary = {
            "trace_count": 1,
            "total_queries": 10,
            "manual_queries": 2,
            "inferred_queries": 1,
            "unscoped_queries": 7,
            "n_plus_one_sequences": [{"fp": "x"}],
            "adapters": ["psycopg"],
            "total_sql_duration_ms": 100.0,
            "entrypoint_coverage": [],
        }
        md = render_summary(summary)
        self.assertIn("**Status**: Attention", md)
        self.assertIn("N+1", md)

    def test_includes_entrypoints_table(self) -> None:
        summary = {
            "trace_count": 1,
            "total_queries": 10,
            "manual_queries": 8,
            "inferred_queries": 2,
            "unscoped_queries": 0,
            "n_plus_one_sequences": [],
            "adapters": ["sqlalchemy"],
            "total_sql_duration_ms": 50.0,
            "entrypoint_coverage": [
                {
                    "name": "GET /users",
                    "query_count": 5,
                    "manual_queries": 4,
                    "inferred_queries": 1,
                    "unscoped_queries": 0,
                    "n_plus_one_count": 0,
                },
                {
                    "name": "POST /orders",
                    "query_count": 5,
                    "manual_queries": 4,
                    "inferred_queries": 1,
                    "unscoped_queries": 0,
                    "n_plus_one_count": 0,
                },
            ],
        }
        md = render_summary(summary)
        self.assertIn("GET /users", md)
        self.assertIn("POST /orders", md)
        self.assertIn("high 100.0%", md)


if __name__ == "__main__":
    unittest.main()
