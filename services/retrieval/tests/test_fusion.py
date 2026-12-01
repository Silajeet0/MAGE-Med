from datetime import UTC, date, datetime

import pytest
from mage_med_contracts.retrieval import RetrievalRequest
from mage_med_retrieval.fusion import in_time_window, lexical_scores, process_query
from pydantic import ValidationError


def test_query_processing_preserves_negation_unicode_codes_and_numbers():
    normalized, terms = process_query(
        "  Show\npatient \uff28\uff42\uff21\uff11\uff43 7.2 not detected 4548-4 "
    )
    assert normalized == "Show patient HbA1c 7.2 not detected 4548-4"
    assert terms == ["hba1c", "7.2", "not", "detected", "4548-4"]
    with pytest.raises(ValueError):
        process_query("z" * 129)


@pytest.mark.parametrize("query", ["", " ", "bad\x00text", "\ud800"])
def test_invalid_queries(query):
    with pytest.raises(ValidationError):
        RetrievalRequest(query=query)


def test_request_contract_bounds_and_times():
    for payload in (
        {"date_from": "2026-02-01", "date_to": "2026-01-01"},
        {"date_from": "2026-01-01T12:00:00"},
        {"limits": {"graph_hops": 3}},
        {"weights": {"vector": 0}},
        {"rrf_k": 0},
    ):
        with pytest.raises(ValidationError):
            RetrievalRequest(query="synthetic", **payload)


def test_temporal_precision_utc_offsets_inclusive_boundaries_and_unknown_time():
    request = RetrievalRequest(
        query="x", date_from="2026-01-15T09:00:00Z", date_to="2026-01-15T09:00:00Z"
    )
    assert in_time_window(datetime(2026, 1, 15, 9, tzinfo=UTC), request)
    assert in_time_window(date(2026, 1, 15), request)  # Date precision overlaps the interval.
    assert not in_time_window(datetime(2026, 1, 15, 9, 0, 1, tzinfo=UTC), request)
    assert not in_time_window(None, request)
    assert in_time_window(None, request.model_copy(update={"include_unknown_time": True}))
    offset = RetrievalRequest(
        query="x", date_from="2026-01-15T14:30:00+05:30", date_to="2026-01-15T09:00:00Z"
    )
    assert in_time_window(datetime(2026, 1, 15, 9, tzinfo=UTC), offset)


def test_keyword_scoring_has_no_hit_for_absent_term():
    from uuid import UUID

    first, second = UUID(int=1), UUID(int=2)
    scores = lexical_scores(
        {first: "synthetic glucose glucose", second: "synthetic telescope"}, ["glucose"]
    )
    assert list(scores) == [first] and scores[first] > 0
    assert lexical_scores({first: "synthetic"}, ["nonexistent"]) == {}
