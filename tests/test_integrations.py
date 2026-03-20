"""Tests for framework integrations and setup defaults."""

from __future__ import annotations

import asyncio
import unittest

from queryargus import MemorySink, setup, teardown
from queryargus.integrations.fastapi import instrument_fastapi
from queryargus.integrations.starlette import instrument_starlette


class _FakeRequest:
    def __init__(self, method: str = "GET", path: str = "/products") -> None:
        self.method = method
        self.url = type("URL", (), {"path": path})()


class _FakeApp:
    def __init__(self) -> None:
        self.middlewares: list[tuple[str, object]] = []

    def middleware(self, kind: str):
        def decorator(fn):
            self.middlewares.append((kind, fn))
            return fn

        return decorator


class IntegrationTests(unittest.TestCase):
    def tearDown(self) -> None:
        teardown()

    def test_fastapi_instrumentation_is_idempotent(self) -> None:
        app = _FakeApp()

        instrument_fastapi(app)
        instrument_fastapi(app)

        self.assertEqual(len(app.middlewares), 1)

    def test_starlette_instrumentation_is_idempotent(self) -> None:
        app = _FakeApp()

        instrument_starlette(app)
        instrument_starlette(app)

        self.assertEqual(len(app.middlewares), 1)

    def test_fastapi_middleware_uses_global_sink_defaults(self) -> None:
        app = _FakeApp()
        memory = MemorySink()
        setup(sink=memory)
        instrument_fastapi(app)

        middleware = app.middlewares[0][1]

        async def call_next(request: _FakeRequest) -> dict[str, str]:
            del request
            return {"ok": "true"}

        result = asyncio.run(middleware(_FakeRequest(), call_next))

        self.assertEqual(result, {"ok": "true"})
        self.assertEqual(len(memory.traces), 1)
        self.assertEqual(memory.traces[0].entrypoint.kind, "http_endpoint")
        self.assertEqual(memory.traces[0].name, "GET /products")

    def test_options_requests_are_skipped(self) -> None:
        app = _FakeApp()
        memory = MemorySink()
        setup(sink=memory)
        instrument_starlette(app)

        middleware = app.middlewares[0][1]

        async def call_next(request: _FakeRequest) -> dict[str, str]:
            del request
            return {"ok": "true"}

        asyncio.run(middleware(_FakeRequest(method="OPTIONS"), call_next))

        self.assertEqual(len(memory.traces), 0)
