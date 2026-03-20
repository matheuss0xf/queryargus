"""Tests for the asyncpg adapter (no real asyncpg dependency)."""

from __future__ import annotations

import asyncio
import unittest

from queryargus import MemorySink, start_trace
from queryargus.adapters.asyncpg import instrument


class _FakeAsyncpgConnection:
    """Minimal asyncpg-like connection stub."""

    async def fetch(self, query: str, *args: object) -> list[dict[str, object]]:
        return [{"id": 1}, {"id": 2}]

    async def fetchrow(self, query: str, *args: object) -> dict[str, object]:
        return {"id": 1}

    async def fetchval(self, query: str, *args: object) -> int:
        return 42

    async def execute(self, query: str, *args: object) -> str:
        return "INSERT 1"


class AsyncpgAdapterTests(unittest.TestCase):
    def test_instrument_patches_fetch(self) -> None:
        conn = _FakeAsyncpgConnection()
        instrument(conn)

        sink = MemorySink()

        async def run() -> None:
            with start_trace("asyncpg.fetch", sink=sink):
                result = await conn.fetch("SELECT * FROM users")
                self.assertEqual(len(result), 2)

        asyncio.run(run())

        self.assertEqual(len(sink.traces), 1)
        trace = sink.traces[0]
        self.assertEqual(len(trace.queries), 1)
        self.assertEqual(trace.queries[0].adapter, "asyncpg")
        self.assertEqual(trace.queries[0].db_system, "postgresql")
        self.assertEqual(trace.queries[0].rowcount, 2)
        self.assertTrue(trace.queries[0].success)

    def test_instrument_patches_all_methods(self) -> None:
        conn = _FakeAsyncpgConnection()
        instrument(conn)

        sink = MemorySink()

        async def run() -> None:
            with start_trace("asyncpg.all", sink=sink):
                await conn.fetch("SELECT 1")
                await conn.fetchrow("SELECT 2")
                await conn.fetchval("SELECT 3")
                await conn.execute("INSERT INTO t VALUES (1)")

        asyncio.run(run())

        trace = sink.traces[0]
        self.assertEqual(len(trace.queries), 4)
        adapters = {q.adapter for q in trace.queries}
        self.assertEqual(adapters, {"asyncpg"})

    def test_instrument_is_idempotent(self) -> None:
        conn = _FakeAsyncpgConnection()
        instrument(conn)
        instrument(conn)

        sink = MemorySink()

        async def run() -> None:
            with start_trace("asyncpg.idempotent", sink=sink):
                await conn.fetch("SELECT 1")

        asyncio.run(run())

        self.assertEqual(len(sink.traces[0].queries), 1)

    def test_instrument_captures_errors(self) -> None:
        conn = _FakeAsyncpgConnection()

        async def failing_fetch(query: str, *args: object) -> list[object]:
            raise ConnectionError("timeout")

        conn.fetch = failing_fetch  # type: ignore[assignment]
        instrument(conn)

        sink = MemorySink()

        async def run() -> None:
            with start_trace("asyncpg.error", sink=sink):
                try:
                    await conn.fetch("SELECT 1")
                except ConnectionError:
                    pass

        asyncio.run(run())

        trace = sink.traces[0]
        self.assertEqual(len(trace.queries), 1)
        self.assertFalse(trace.queries[0].success)
        self.assertIn("ConnectionError", trace.queries[0].error or "")


if __name__ == "__main__":
    unittest.main()
