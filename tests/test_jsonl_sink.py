"""Tests for JSONL trace persistence."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from queryargus import JsonlSink, start_trace


class JsonlSinkTests(unittest.TestCase):
    def test_jsonl_sink_writes_serialized_trace(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "traces.jsonl"
            sink = JsonlSink(path)

            with start_trace("create_stock", sink=sink, metadata={"service": "inventory-api"}):
                pass

            payload = json.loads(path.read_text(encoding="utf-8").strip())

        self.assertEqual(payload["name"], "create_stock")
        self.assertEqual(payload["entrypoint"]["kind"], "custom")
        self.assertEqual(payload["metadata"]["service"], "inventory-api")
        self.assertEqual(payload["status"], "ok")


if __name__ == "__main__":
    unittest.main()
