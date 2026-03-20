"""End-to-end test: setup → middleware → queries → sink → report."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from queryargus import MemorySink, setup, teardown
from queryargus.cli.report import load_traces, main, summarize_rows
from queryargus.integrations.fastapi import instrument_fastapi
from queryargus.sinks.jsonl import JsonlSink

try:
    from sqlalchemy import create_engine, text
except ImportError:  # pragma: no cover
    create_engine = None
    text = None


class _FakeRequest:
    def __init__(self, method: str = "GET", path: str = "/products") -> None:
        self.method = method
        self.url = type("URL", (), {"path": path})()


class _FakeApp:
    def __init__(self) -> None:
        self.middlewares: list[tuple[str, object]] = []

    def middleware(self, kind: str):  # type: ignore[no-untyped-def]
        def decorator(fn):  # type: ignore[no-untyped-def]
            self.middlewares.append((kind, fn))
            return fn

        return decorator


@unittest.skipUnless(create_engine is not None, "sqlalchemy is not installed")
class EndToEndTests(unittest.TestCase):
    def tearDown(self) -> None:
        teardown()

    def test_full_pipeline_setup_to_report(self) -> None:
        """Complete pipeline: setup → HTTP middleware → SQL queries → JSONL → report."""

        with tempfile.TemporaryDirectory() as tmpdir:
            jsonl_path = Path(tmpdir) / "traces.jsonl"
            memory = MemorySink()
            jsonl = JsonlSink(jsonl_path)

            # 1. Setup with both sinks
            setup(sink=[memory, jsonl])

            # 2. Instrument SQLAlchemy engine
            engine = create_engine("sqlite:///:memory:")
            from queryargus.adapters.sqlalchemy import instrument

            instrument(engine)

            # 3. Instrument FastAPI-like app
            app = _FakeApp()
            instrument_fastapi(app)
            middleware = app.middlewares[0][1]

            # 4. Simulate HTTP request that executes SQL queries
            async def call_next(request: _FakeRequest) -> dict[str, str]:
                del request
                with engine.connect() as conn:
                    conn.execute(
                        text(
                            "CREATE TABLE IF NOT EXISTS products "
                            "(id INTEGER PRIMARY KEY, name TEXT)"
                        )
                    )
                    conn.execute(text("INSERT INTO products (name) VALUES ('Widget')"))
                    conn.execute(text("SELECT * FROM products"))
                    conn.execute(text("SELECT * FROM products WHERE id = 1"))
                    conn.commit()
                return {"ok": "true"}

            result = asyncio.run(middleware(_FakeRequest(), call_next))
            self.assertEqual(result, {"ok": "true"})

            # 5. Verify memory sink captured the trace
            self.assertEqual(len(memory.traces), 1)
            trace = memory.traces[0]
            self.assertEqual(trace.entrypoint.kind, "http_endpoint")
            self.assertEqual(trace.name, "GET /products")
            self.assertGreaterEqual(len(trace.queries), 4)
            self.assertEqual(trace.status, "ok")

            # 6. Verify JSONL was written
            self.assertTrue(jsonl_path.exists())
            rows = load_traces(jsonl_path)
            self.assertEqual(len(rows), 1)
            self.assertIn("queries", rows[0])
            self.assertGreaterEqual(len(rows[0]["queries"]), 4)

            # 7. Verify report generation — text format
            summary = summarize_rows(rows)
            self.assertEqual(summary["trace_count"], 1)
            self.assertGreaterEqual(summary["total_queries"], 4)
            self.assertEqual(summary["adapters"], ["sqlalchemy"])

            # 8. Verify report generation — HTML format
            import io
            from contextlib import redirect_stdout

            report_dir = Path(tmpdir) / "report"
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = main([str(jsonl_path), "--format", "html", "--output", str(report_dir)])

            self.assertEqual(exit_code, 0)
            index_html = (report_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("QueryArgus Coverage Report", index_html)
            self.assertIn("GET /products", index_html)

            # 9. Verify entrypoint detail page exists
            entrypoint_files = list((report_dir / "entrypoints").glob("*.html"))
            self.assertGreaterEqual(len(entrypoint_files), 1)
            detail_html = entrypoint_files[0].read_text(encoding="utf-8")
            self.assertIn("products", detail_html)

    def test_full_pipeline_with_error_trace(self) -> None:
        """Pipeline with an error during request handling."""

        memory = MemorySink()
        setup(sink=memory)

        engine = create_engine("sqlite:///:memory:")
        from queryargus.adapters.sqlalchemy import instrument

        instrument(engine)

        app = _FakeApp()
        instrument_fastapi(app)
        middleware = app.middlewares[0][1]

        async def failing_call_next(request: _FakeRequest) -> dict[str, str]:
            del request
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            raise ValueError("something went wrong")

        with self.assertRaises(ValueError):
            asyncio.run(middleware(_FakeRequest(path="/crash"), failing_call_next))

        self.assertEqual(len(memory.traces), 1)
        trace = memory.traces[0]
        self.assertEqual(trace.status, "error")
        self.assertIn("ValueError", trace.error or "")
        self.assertEqual(len(trace.queries), 1)


if __name__ == "__main__":
    unittest.main()
