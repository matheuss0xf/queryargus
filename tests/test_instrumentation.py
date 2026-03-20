"""Tests for low-code scope instrumentation helpers."""

from __future__ import annotations

import unittest

from queryargus import MemorySink, instrument_object_methods, start_trace
from queryargus.adapters import instrument_sqlalchemy

try:
    from sqlalchemy import create_engine, text
except ImportError:  # pragma: no cover - optional dependency
    create_engine = None
    text = None


@unittest.skipUnless(create_engine is not None, "sqlalchemy is not installed")
class InstrumentationTests(unittest.TestCase):
    def test_instrument_object_methods_wraps_sync_methods(self) -> None:
        class ProductRepository:
            def load(self, engine) -> None:
                with engine.connect() as connection:
                    connection.execute(text("select 1"))

        engine = create_engine("sqlite:///:memory:")
        instrument_sqlalchemy(engine)
        repository = instrument_object_methods(ProductRepository(), namespace="products")
        sink = MemorySink()

        with start_trace("products.endpoint", sink=sink) as trace:
            repository.load(engine)

        self.assertEqual(len(trace.queries), 1)
        self.assertEqual(trace.queries[0].scope_path, ["products.load"])
        self.assertEqual(trace.queries[0].scope_kind, "manual")


if __name__ == "__main__":
    unittest.main()
