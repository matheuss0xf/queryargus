"""Tests for the JSONL report CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from queryargus.cli.report import load_traces, main, summarize_rows


class CliReportTests(unittest.TestCase):
    def test_load_and_summarize_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            row = {
                "trace_id": "trc_1",
                "status": "ok",
                "entrypoint": {"name": "stock.endpoint"},
                "queries": [
                    {"adapter": "sqlalchemy", "scope_path": ["stock_repository.load"]},
                    {"adapter": "sqlalchemy", "scope_path": []},
                ],
            }
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")

            rows = load_traces(path)
            summary = summarize_rows(rows)

        self.assertEqual(summary["trace_count"], 1)
        self.assertEqual(summary["total_queries"], 2)
        self.assertEqual(summary["scoped_queries"], 1)
        self.assertEqual(summary["manual_queries"], 1)
        self.assertEqual(summary["inferred_queries"], 0)
        self.assertEqual(summary["unscoped_queries"], 1)
        self.assertEqual(summary["n_plus_one_sequences_detected"], 0)
        self.assertEqual(summary["entrypoints"], ["stock.endpoint"])
        self.assertEqual(summary["adapters"], ["sqlalchemy"])
        self.assertEqual(summary["entrypoint_coverage"][0]["name"], "stock.endpoint")
        self.assertEqual(summary["entrypoint_coverage"][0]["query_count"], 2)

    def test_summarize_rows_counts_inferred_scopes(self) -> None:
        rows = [
            {
                "trace_id": "trc_1",
                "status": "ok",
                "entrypoint": {"name": "GET /stores"},
                "queries": [
                    {
                        "adapter": "sqlalchemy",
                        "scope_path": ["stores.StoreRepository.list"],
                        "scope_kind": "inferred",
                    }
                ],
            }
        ]

        summary = summarize_rows(rows)

        self.assertEqual(summary["scoped_queries"], 1)
        self.assertEqual(summary["manual_queries"], 0)
        self.assertEqual(summary["inferred_queries"], 1)
        self.assertEqual(summary["unscoped_queries"], 0)
        self.assertEqual(summary["n_plus_one_sequences_detected"], 0)

    def test_main_renders_text_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            row = {
                "trace_id": "trc_1",
                "status": "error",
                "entrypoint": {"name": "stock.endpoint"},
                "queries": [],
            }
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = main([str(path)])

        output = buffer.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("QueryArgus Report", output)
        self.assertIn("Error traces: 1", output)
        self.assertIn("N+1 sequences detected: 0", output)

    def test_main_writes_html_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            output_dir = Path(tmpdir) / "report"
            row = {
                "trace_id": "trc_1",
                "name": "GET /stores",
                "status": "ok",
                "entrypoint": {"name": "GET /stores"},
                "queries": [
                    {
                        "adapter": "sqlalchemy",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 3.2,
                        "source": {"file": "app/repositories/stores.py", "line": 42},
                    },
                    {
                        "adapter": "sqlalchemy",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 4.1,
                        "source": {"file": "app/repositories/stores.py", "line": 42},
                    },
                    {
                        "adapter": "sqlalchemy",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 5.2,
                        "source": {"file": "app/repositories/stores.py", "line": 42},
                    },
                ],
            }
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = main([str(path), "--format", "html", "--output", str(output_dir)])

            output = buffer.getvalue()
            index_report = (output_dir / "index.html").read_text(encoding="utf-8")
            detail_report = next((output_dir / "entrypoints").glob("*.html")).read_text(
                encoding="utf-8"
            )

        self.assertEqual(exit_code, 0)
        self.assertIn("HTML report written to", output)
        self.assertIn("QueryArgus Coverage Report", index_report)
        self.assertIn("GET /stores", index_report)
        self.assertIn("entrypoints/", index_report)
        self.assertIn("Where To Start", index_report)
        self.assertIn("Recommended Next Steps", index_report)
        self.assertIn("N+1 risk", index_report)
        self.assertIn("Hotspot Fingerprints", index_report)
        self.assertIn("N+1 Sequences", index_report)
        self.assertIn("Source</th><th>Context</th><th>Confidence</th>", index_report)
        self.assertIn("app/repositories/stores.py:42", index_report)
        self.assertIn("GET /stores", detail_report)
        self.assertIn("Where To Start", detail_report)
        self.assertIn("Recommended Next Steps", detail_report)
        self.assertIn("loop often lives in a service", detail_report)
        self.assertIn("stores.list", detail_report)
        self.assertIn("inferred", detail_report)
        self.assertIn("app/repositories/stores.py:42", detail_report)
        self.assertIn("Hotspot Sources", detail_report)
        self.assertIn("N+1 Sequences", detail_report)
        self.assertIn("Source</th><th>Context</th><th>Confidence</th>", detail_report)

    def test_main_rejects_html_output_when_path_is_existing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            output_file = Path(tmpdir) / "report.svg"
            row = {
                "trace_id": "trc_1",
                "status": "ok",
                "entrypoint": {"name": "stock.endpoint"},
                "queries": [],
            }
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            output_file.write_text("existing", encoding="utf-8")

            stderr = io.StringIO()
            with self.assertRaises(SystemExit) as exc:
                with redirect_stderr(stderr):
                    main([str(path), "--format", "html", "--output", str(output_file)])

        self.assertEqual(exc.exception.code, 2)
        self.assertIn("--format html expects --output to be a directory path", stderr.getvalue())

    def test_main_writes_n_plus_one_badge(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            output_path = Path(tmpdir) / "artifacts" / "badges" / "n-plus-one.svg"
            row = {
                "trace_id": "trc_1",
                "name": "GET /stores",
                "status": "ok",
                "entrypoint": {"name": "GET /stores"},
                "queries": [
                    {
                        "adapter": "sqlalchemy",
                        "operation": "select",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 3.2,
                    },
                    {
                        "adapter": "sqlalchemy",
                        "operation": "select",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 4.1,
                    },
                    {
                        "adapter": "sqlalchemy",
                        "operation": "select",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 5.2,
                    },
                ],
            }
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = main(
                    [
                        str(path),
                        "--format",
                        "badge",
                        "--badge-type",
                        "n-plus-one",
                        "--output",
                        str(output_path),
                    ]
                )

            output = buffer.getvalue()
            self.assertTrue(output_path.exists())
            svg = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn("Badge written to", output)
        self.assertIn("N+1 queries", svg)
        self.assertIn(">1</text>", svg)

    def test_main_writes_markdown_summary_with_n_plus_one_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            output_path = Path(tmpdir) / "artifacts" / "reports" / "summary.md"
            row = {
                "trace_id": "trc_1",
                "name": "GET /stores",
                "status": "ok",
                "entrypoint": {"name": "GET /stores"},
                "queries": [
                    {
                        "adapter": "sqlalchemy",
                        "operation": "select",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 3.2,
                    },
                    {
                        "adapter": "sqlalchemy",
                        "operation": "select",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 4.1,
                    },
                    {
                        "adapter": "sqlalchemy",
                        "operation": "select",
                        "scope_path": ["stores.list"],
                        "scope_kind": "inferred",
                        "fingerprint": "select * from stores where account_id = ?",
                        "statement": "select * from stores where account_id = ?",
                        "duration_ms": 5.2,
                    },
                ],
            }
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = main([str(path), "--format", "summary", "--output", str(output_path)])

            output = buffer.getvalue()
            self.assertTrue(output_path.exists())
            summary_md = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn("Summary written to", output)
        self.assertIn("| N+1 Sequences | 1 |", summary_md)
        self.assertIn("1 N+1 pattern(s) detected", summary_md)


if __name__ == "__main__":
    unittest.main()
