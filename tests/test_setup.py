"""Tests for queryargus.setup() and global sink fallback."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from unittest.mock import patch

import pytest

from queryargus import MemorySink, setup, start_trace, teardown, traced
from queryargus._internal.registry import (
    get_global_config,
    get_global_sinks,
    is_setup_done,
    reset_globals,
)
from queryargus.config import TraceConfig

queryargus_setup_module = import_module("queryargus.setup")


@pytest.fixture(autouse=True)
def _clean_globals():
    """Guarantee a clean global state for each test."""
    yield
    reset_globals()


# ── setup basics ──────────────────────────────────────────────


class TestSetupDefaults:
    def test_setup_creates_jsonl_sink_by_default(self, tmp_path: Path) -> None:
        output = tmp_path / "traces.jsonl"
        setup(output=output)

        sinks = get_global_sinks()
        assert len(sinks) == 1
        assert sinks[0].path == output
        assert is_setup_done()

    def test_setup_with_memory_sink_shortcut(self) -> None:
        setup(sink="memory")

        sinks = get_global_sinks()
        assert len(sinks) == 1
        assert isinstance(sinks[0], MemorySink)

    def test_setup_with_sink_instance(self) -> None:
        memory = MemorySink()
        setup(sink=memory)

        sinks = get_global_sinks()
        assert len(sinks) == 1
        assert sinks[0] is memory

    def test_setup_with_multiple_sinks(self, tmp_path: Path) -> None:
        from queryargus.sinks.jsonl import JsonlSink

        memory = MemorySink()
        jsonl = JsonlSink(tmp_path / "out.jsonl")
        setup(sink=[memory, jsonl])

        assert len(get_global_sinks()) == 2

    def test_setup_with_config(self) -> None:
        cfg = TraceConfig(capture_parameters=True)
        setup(sink="memory", config=cfg)

        assert get_global_config() is cfg

    def test_setup_unknown_sink_raises(self) -> None:
        with pytest.raises(ValueError, match="unknown sink shortcut"):
            setup(sink="redis")


class TestTeardown:
    def test_teardown_resets_everything(self) -> None:
        setup(sink="memory")
        assert is_setup_done()

        teardown()

        assert not is_setup_done()
        assert get_global_sinks() == ()
        assert get_global_config() is None


# ── sink fallback with @traced ────────────────────────────────


class TestTracedGlobalFallback:
    def test_traced_uses_global_sink(self) -> None:
        memory = MemorySink()
        setup(sink=memory)

        @traced
        def do_work() -> str:
            return "done"

        result = do_work()

        assert result == "done"
        assert len(memory.traces) == 1
        assert memory.traces[0].name.endswith("do_work")

    def test_traced_with_explicit_sink_overrides_global(self) -> None:
        global_memory = MemorySink()
        local_memory = MemorySink()
        setup(sink=global_memory)

        @traced(sink=local_memory)
        def do_work() -> str:
            return "done"

        do_work()

        assert len(global_memory.traces) == 0
        assert len(local_memory.traces) == 1

    def test_traced_with_name_uses_global_sink(self) -> None:
        memory = MemorySink()
        setup(sink=memory)

        @traced("my_task")
        def do_work() -> str:
            return "done"

        do_work()

        assert len(memory.traces) == 1
        assert memory.traces[0].name == "my_task"


# ── sink fallback with start_trace ────────────────────────────


class TestStartTraceGlobalFallback:
    def test_start_trace_uses_global_sink(self) -> None:
        memory = MemorySink()
        setup(sink=memory)

        with start_trace("batch_job"):
            pass

        assert len(memory.traces) == 1
        assert memory.traces[0].name == "batch_job"

    def test_start_trace_with_explicit_sink_overrides_global(self) -> None:
        global_memory = MemorySink()
        local_memory = MemorySink()
        setup(sink=global_memory)

        with start_trace("batch_job", sink=local_memory):
            pass

        assert len(global_memory.traces) == 0
        assert len(local_memory.traces) == 1


# ── adapter auto-detection ────────────────────────────────────


class TestAdapterDetection:
    def test_unknown_adapter_raises(self) -> None:
        with pytest.raises(TypeError, match="cannot auto-detect adapter"):
            setup(sink="memory", adapter="not_an_engine")

    def test_sqlalchemy_engine_detected(self) -> None:
        """Verify that a SQLAlchemy-like object triggers the adapter."""

        class FakeEngine:
            _queryargus_instrumented = False

        fake = FakeEngine()
        fake.__class__.__name__ = "Engine"
        fake.__class__.__module__ = "sqlalchemy.engine.base"

        with patch.object(queryargus_setup_module, "_instrument_adapter") as mock_instrument:
            setup(sink="memory", adapter=fake)
            mock_instrument.assert_called_once_with(fake)


# ── framework auto-detection ─────────────────────────────────


class TestFrameworkDetection:
    def test_unknown_framework_raises(self) -> None:
        with pytest.raises(TypeError, match="cannot auto-detect framework"):
            setup(sink="memory", framework="not_an_app")

    def test_fastapi_app_detected(self) -> None:
        class FakeApp:
            pass

        fake = FakeApp()
        fake.__class__.__name__ = "FastAPI"
        fake.__class__.__module__ = "fastapi.applications"

        with patch.object(queryargus_setup_module, "_instrument_framework") as mock_instrument:
            setup(sink="memory", framework=fake)
            mock_instrument.assert_called_once()
