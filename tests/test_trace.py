"""Basic tests for QueryArgus trace behavior."""

from __future__ import annotations

import unittest

from queryargus import MemorySink, NestedTraceError, start_trace, trace_scope, traced


class TraceTests(unittest.TestCase):
    def test_start_trace_flushes_memory_sink(self) -> None:
        sink = MemorySink()

        with start_trace("create_stock", sink=sink) as trace:
            self.assertEqual(trace.status, "running")

        self.assertEqual(trace.status, "ok")
        self.assertEqual(len(sink.traces), 1)
        self.assertIs(sink.traces[0], trace)

    def test_nested_trace_raises(self) -> None:
        with start_trace("outer"):
            with self.assertRaises(NestedTraceError):
                with start_trace("inner"):
                    self.fail("inner trace should not open")

    def test_trace_scope_records_scope(self) -> None:
        with start_trace("sync_inventory") as trace:
            with trace_scope("inventory_repository.load_snapshot"):
                pass

        self.assertEqual(len(trace.scopes), 1)
        self.assertEqual(trace.scopes[0].name, "inventory_repository.load_snapshot")
        self.assertEqual(trace.scopes[0].depth, 1)
        self.assertIsNotNone(trace.scopes[0].duration_ms)

    def test_trace_scope_is_noop_without_active_trace(self) -> None:
        with trace_scope("noop.scope"):
            pass

    def test_traced_decorator_opens_trace(self) -> None:
        sink = MemorySink()

        @traced("stock.rebuild_projection", sink=sink)
        def rebuild_projection() -> str:
            return "ok"

        result = rebuild_projection()

        self.assertEqual(result, "ok")
        self.assertEqual(len(sink.traces), 1)
        self.assertEqual(sink.traces[0].entrypoint.kind, "function")
        self.assertEqual(sink.traces[0].entrypoint.name, "stock.rebuild_projection")


if __name__ == "__main__":
    unittest.main()
