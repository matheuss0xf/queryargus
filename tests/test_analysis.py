"""Tests for analysis heuristics and reports."""

from __future__ import annotations

from queryargus.analysis import compute_hotspots, detect_n_plus_one_sequences, summarize_trace
from queryargus.models import Entrypoint, QueryEvent, SourceLocation, Trace


def test_detect_n_plus_one_sequences_uses_contiguous_context() -> None:
    trace = Trace(
        trace_id="trc_1",
        name="stores.list",
        entrypoint=Entrypoint(kind="http", name="GET /stores"),
    )
    trace.queries = [
        QueryEvent(
            "q1",
            "sqlalchemy",
            "SELECT * FROM stores WHERE id = ?",
            "stores.by_id",
            2.0,
            True,
            ordinal=1,
            scope_path=["stores.list"],
            scope_kind="inferred",
            source=SourceLocation(file="app/repos/stores.py", line=10),
        ),
        QueryEvent(
            "q2",
            "sqlalchemy",
            "SELECT * FROM stores WHERE id = ?",
            "stores.by_id",
            3.0,
            True,
            ordinal=2,
            scope_path=["stores.list"],
            scope_kind="inferred",
            source=SourceLocation(file="app/repos/stores.py", line=10),
        ),
        QueryEvent(
            "q3",
            "sqlalchemy",
            "SELECT * FROM stores WHERE id = ?",
            "stores.by_id",
            4.0,
            True,
            ordinal=3,
            scope_path=["stores.list"],
            scope_kind="inferred",
            source=SourceLocation(file="app/repos/stores.py", line=10),
        ),
        QueryEvent(
            "q4",
            "sqlalchemy",
            "SELECT count(*) FROM stores",
            "stores.count",
            12.0,
            True,
            ordinal=4,
            scope_path=["stores.summary"],
            scope_kind="manual",
            source=SourceLocation(file="app/repos/stores.py", line=22),
        ),
        QueryEvent(
            "q5",
            "sqlalchemy",
            "SELECT * FROM stores WHERE id = ?",
            "stores.by_id",
            5.0,
            True,
            ordinal=5,
            scope_path=["stores.other"],
            scope_kind="manual",
            source=SourceLocation(file="app/repos/stores.py", line=30),
        ),
    ]

    sequences = detect_n_plus_one_sequences(trace)

    assert len(sequences) == 1
    assert sequences[0]["fingerprint"] == "stores.by_id"
    assert sequences[0]["count"] == 3
    assert sequences[0]["start_ordinal"] == 1
    assert sequences[0]["end_ordinal"] == 3
    assert sequences[0]["context_type"] == "scope"
    assert sequences[0]["context_value"] == "stores.list"
    assert sequences[0]["confidence"] == "high"


def test_compute_hotspots_and_summarize_trace() -> None:
    trace = Trace(
        trace_id="trc_2",
        name="stores.list",
        entrypoint=Entrypoint(kind="http", name="GET /stores"),
    )
    trace.queries = [
        QueryEvent(
            "q1",
            "sqlalchemy",
            "SELECT * FROM stores WHERE id = ?",
            "stores.by_id",
            2.0,
            True,
            scope_path=["stores.list"],
            scope_kind="inferred",
            source=SourceLocation(file="app/repos/stores.py", line=10),
        ),
        QueryEvent(
            "q2",
            "sqlalchemy",
            "SELECT * FROM stores WHERE id = ?",
            "stores.by_id",
            3.0,
            True,
            scope_path=["stores.list"],
            scope_kind="inferred",
            source=SourceLocation(file="app/repos/stores.py", line=10),
        ),
        QueryEvent(
            "q3",
            "sqlalchemy",
            "SELECT count(*) FROM stores",
            "stores.count",
            15.0,
            True,
            scope_path=["stores.summary"],
            scope_kind="manual",
            source=SourceLocation(file="app/repos/stores.py", line=22),
        ),
    ]

    hotspots = compute_hotspots(trace)
    report = summarize_trace(trace)

    assert hotspots["fingerprints"][0]["fingerprint"] == "stores.count"
    assert hotspots["scopes"][0]["scope"] == "stores.summary"
    assert hotspots["sources"][0]["source"] == "app/repos/stores.py:22"
    assert "n_plus_one_sequences" in report
    assert "hotspots" in report
