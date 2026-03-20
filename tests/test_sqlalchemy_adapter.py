"""Integration tests for the SQLAlchemy adapter."""

from __future__ import annotations

import unittest

from queryargus import MemorySink, start_trace, trace_scope
from queryargus.adapters import instrument_sqlalchemy

try:
    from sqlalchemy import create_engine, text
except ImportError:  # pragma: no cover - optional dependency
    create_engine = None
    text = None


@unittest.skipUnless(create_engine is not None, "sqlalchemy is not installed")
class SqlAlchemyAdapterTests(unittest.TestCase):
    def test_sqlalchemy_adapter_records_queries(self) -> None:
        engine = create_engine("sqlite:///:memory:")
        instrument_sqlalchemy(engine)
        sink = MemorySink()

        with start_trace("sqlalchemy.query", sink=sink) as trace:
            with trace_scope("repository.load"):
                with engine.connect() as connection:
                    connection.execute(text("select 1"))

        self.assertEqual(len(trace.queries), 1)
        self.assertEqual(trace.queries[0].adapter, "sqlalchemy")
        self.assertEqual(trace.queries[0].scope_path, ["repository.load"])
        self.assertEqual(trace.queries[0].scope_kind, "manual")
        self.assertEqual(trace.queries[0].db_system, "sqlite")

    def test_sqlalchemy_adapter_is_idempotent(self) -> None:
        engine = create_engine("sqlite:///:memory:")
        instrument_sqlalchemy(engine)
        instrument_sqlalchemy(engine)
        sink = MemorySink()

        with start_trace("sqlalchemy.idempotent", sink=sink) as trace:
            with engine.connect() as connection:
                connection.execute(text("select 1"))

        self.assertEqual(len(trace.queries), 1)
        self.assertTrue(trace.queries[0].scope_path)
        self.assertEqual(trace.queries[0].scope_kind, "inferred")
        self.assertIsNotNone(trace.queries[0].source)
        self.assertTrue(str(trace.queries[0].source.file).endswith("test_sqlalchemy_adapter.py"))


if __name__ == "__main__":
    unittest.main()
