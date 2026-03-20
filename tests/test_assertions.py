"""Tests for QueryArgus testing assertions and capture utilities."""

import pytest

from queryargus._internal.collector import record_query
from queryargus.models import Entrypoint, QueryEvent, Trace
from queryargus.testing import (
    assert_all_queries_scoped,
    assert_max_duration_ms,
    assert_no_n_plus_one,
    assert_no_repeated_queries,
    assert_query_count_at_most,
    capture_queries,
)
from queryargus.trace import start_trace


@pytest.fixture
def mock_trace() -> Trace:
    return Trace(
        trace_id="trc_123",
        name="test_trace",
        entrypoint=Entrypoint(kind="test", name="test"),
    )


def test_assert_query_count_at_most(mock_trace: Trace):
    mock_trace.queries = [
        QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True),
        QueryEvent("q2", "sqla", "SELECT 2", "fp2", 1.0, True),
    ]

    # Should pass
    assert_query_count_at_most(mock_trace, 2)
    assert_query_count_at_most(mock_trace, 5)

    # Should fail
    with pytest.raises(AssertionError, match="expected at most 1 queries, got 2"):
        assert_query_count_at_most(mock_trace, 1)


def test_assert_no_repeated_queries(mock_trace: Trace):
    mock_trace.queries = [
        QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True),
        QueryEvent("q2", "sqla", "SELECT 2", "fp2", 1.0, True),
    ]

    # Should pass
    assert_no_repeated_queries(mock_trace)

    # Should fail
    mock_trace.queries.append(QueryEvent("q3", "sqla", "SELECT 1", "fp1", 1.0, True))
    with pytest.raises(AssertionError, match="repeated queries detected"):
        assert_no_repeated_queries(mock_trace)


def test_assert_no_n_plus_one(mock_trace: Trace):
    mock_trace.queries = [
        QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True),
        QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True),
    ]

    # Should pass (default threshold is 2)
    assert_no_n_plus_one(mock_trace)

    # Should fail
    mock_trace.queries.append(QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True))
    with pytest.raises(AssertionError, match=r"possible N\+1 detected"):
        assert_no_n_plus_one(mock_trace)

    # Custom threshold
    assert_no_n_plus_one(mock_trace, threshold=3)


def test_assert_no_n_plus_one_ignores_non_contiguous_repeats(mock_trace: Trace):
    mock_trace.queries = [
        QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True),
        QueryEvent("q2", "sqla", "SELECT 2", "fp2", 1.0, True),
        QueryEvent("q3", "sqla", "SELECT 1", "fp1", 1.0, True),
        QueryEvent("q4", "sqla", "SELECT 3", "fp3", 1.0, True),
        QueryEvent("q5", "sqla", "SELECT 1", "fp1", 1.0, True),
    ]

    assert_no_n_plus_one(mock_trace)


def test_assert_max_duration_ms(mock_trace: Trace):
    mock_trace.queries = [
        QueryEvent("q1", "sqla", "SELECT 1", "fp1", 50.0, True),
        QueryEvent("q2", "sqla", "SELECT 2", "fp2", 60.0, True),
    ]

    # Should pass
    assert_max_duration_ms(mock_trace, 120.0)

    # Should fail
    with pytest.raises(AssertionError, match="total SQL duration 110.0ms exceeded limit"):
        assert_max_duration_ms(mock_trace, 100.0)


def test_assert_all_queries_scoped(mock_trace: Trace):
    # Fully scoped
    mock_trace.queries = [
        QueryEvent(
            "q1", "sqla", "SELECT 1", "fp1", 1.0, True, scope_path=["a"], scope_kind="manual"
        ),
    ]
    assert_all_queries_scoped(mock_trace)

    # Inferred scope
    mock_trace.queries = [
        QueryEvent(
            "q2", "sqla", "SELECT 2", "fp2", 1.0, True, scope_path=["b"], scope_kind="inferred"
        ),
    ]
    assert_all_queries_scoped(mock_trace)

    # Unscoped
    mock_trace.queries.append(
        QueryEvent("q3", "sqla", "SELECT 3", "fp3", 1.0, True, scope_path=[], scope_kind="none")
    )
    with pytest.raises(AssertionError, match="1 queries without scope"):
        assert_all_queries_scoped(mock_trace)


def test_capture_queries_new_trace():
    with capture_queries("test_capture") as captured:
        record_query(QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True))
        record_query(QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True))

    assert captured.count == 2
    assert captured.statements == ["SELECT 1", "SELECT 1"]
    assert captured.total_duration_ms == 2.0
    assert captured.trace.name == "test_capture"


def test_capture_queries_existing_trace():
    with start_trace("outer") as trace:
        record_query(QueryEvent("q0", "sqla", "SELECT 0", "fp0", 1.0, True))

        with capture_queries() as captured:
            record_query(QueryEvent("q1", "sqla", "SELECT 1", "fp1", 1.0, True))
            record_query(QueryEvent("q2", "sqla", "SELECT 2", "fp2", 1.0, True))

        record_query(QueryEvent("q3", "sqla", "SELECT 3", "fp3", 1.0, True))

    assert captured.count == 2
    assert captured.statements == ["SELECT 1", "SELECT 2"]
    assert len(trace.queries) == 4
    assert captured.trace is trace
