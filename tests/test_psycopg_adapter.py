"""Tests for the psycopg adapter (no real psycopg dependency)."""

from __future__ import annotations

import unittest

from queryargus import MemorySink, start_trace
from queryargus.adapters.psycopg import instrument


class _FakeCursor:
    """Minimal cursor stub with an execute method."""

    rowcount = 0

    def execute(self, query: str, params: object = None, **kwargs: object) -> None:
        pass


class _FakeConnection:
    """Minimal psycopg-like connection stub."""

    cursor_factory = _FakeCursor


class PsycopgAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        # Reset patch state between tests
        _FakeCursor.execute = lambda self, query, params=None, **kw: None  # type: ignore[assignment]
        if hasattr(_FakeCursor, "_queryargus_patched"):
            del _FakeCursor._queryargus_patched
        if hasattr(_FakeConnection, "_queryargus_instrumented"):
            del _FakeConnection._queryargus_instrumented

    def test_instrument_patches_cursor_execute(self) -> None:
        conn = _FakeConnection()
        instrument(conn)

        sink = MemorySink()
        with start_trace("psycopg.test", sink=sink) as trace:
            cursor = _FakeCursor()
            cursor.execute("SELECT 1")

        self.assertEqual(len(trace.queries), 1)
        self.assertEqual(trace.queries[0].adapter, "psycopg")
        self.assertEqual(trace.queries[0].db_system, "postgresql")
        self.assertIn("select ?", trace.queries[0].fingerprint)
        self.assertTrue(trace.queries[0].success)

    def test_instrument_is_idempotent(self) -> None:
        conn = _FakeConnection()
        instrument(conn)
        instrument(conn)

        sink = MemorySink()
        with start_trace("psycopg.idempotent", sink=sink) as trace:
            cursor = _FakeCursor()
            cursor.execute("SELECT 1")

        self.assertEqual(len(trace.queries), 1)

    def test_instrument_captures_errors(self) -> None:
        conn = _FakeConnection()

        # original = _FakeCursor.execute

        def failing_execute(
            self: object, query: str, params: object = None, **kwargs: object
        ) -> None:
            raise RuntimeError("connection lost")

        _FakeCursor.execute = failing_execute  # type: ignore[assignment]
        # Need to reset so it re-patches
        if hasattr(_FakeCursor, "_queryargus_patched"):
            del _FakeCursor._queryargus_patched
        if hasattr(conn, "_queryargus_instrumented"):
            del conn._queryargus_instrumented

        instrument(conn)

        sink = MemorySink()
        with start_trace("psycopg.error", sink=sink) as trace:
            cursor = _FakeCursor()
            try:
                cursor.execute("SELECT 1")
            except RuntimeError:
                pass

        self.assertEqual(len(trace.queries), 1)
        self.assertFalse(trace.queries[0].success)
        self.assertIn("RuntimeError", trace.queries[0].error or "")


if __name__ == "__main__":
    unittest.main()
