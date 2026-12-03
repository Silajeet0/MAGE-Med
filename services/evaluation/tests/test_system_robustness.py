"""Additional robustness profiles preserve both patient-data modalities and legacy defaults."""

import pytest
from mage_med_evaluation.backend import ResearchBackend
from mage_med_evaluation.reliability import DEFAULT_SCENARIOS, prepare_missing, reliability
from mage_med_evaluation.research_models import Settings


def test_missing_labs_preserves_nonlab_structured_data_and_real_note_import(tmp_path):
    backend = ResearchBackend(tmp_path, Settings())
    try:
        backend.prepare()
        patient = prepare_missing(backend, "missing_labs", 0)
        evidence = list(backend.store.snapshot(patient).evidence.values())
        assert evidence and all(e.source.record_type != "observation" for e in evidence)
        assert any(e.content for e in evidence)
        assert any(e.structured_fact for e in evidence)
        assert backend.store.snapshot(backend.patient).fingerprint == backend.fingerprint
        legacy = prepare_missing(backend, "missing_structured_history", 0)
        assert all(
            e.source.dataset_id == "research-notes-only-0"
            for e in backend.store.snapshot(legacy).evidence.values()
        )
        with pytest.raises(ValueError, match="invalid_missing_data_scenario"):
            prepare_missing(backend, "invented_case", 0)
    finally:
        backend.close()


@pytest.mark.parametrize("scenarios", [(), ("unknown",), ("healthy", "healthy"), ("a2a_recovery",)])
def test_invalid_profiles_reject_before_service_or_filesystem_access(scenarios):
    with pytest.raises(ValueError, match="invalid_reliability_scenarios"):
        reliability(None, 0, scenarios=scenarios)
    assert DEFAULT_SCENARIOS == (
        "healthy",
        "missing_notes",
        "missing_structured_history",
        "a2a_outage",
        "a2a_recovery",
    )


def test_each_scenario_chooses_distinct_ports_even_if_allocator_repeats(monkeypatch):
    from mage_med_backend import demo
    from mage_med_evaluation.reliability import _choose_port

    ports = iter([50000, 50000, 50001])
    monkeypatch.setattr(demo, "port", lambda: next(ports))
    used = set()
    assert _choose_port(used) == 50000
    assert _choose_port(used) == 50001


def test_port_selection_cannot_loop_forever(monkeypatch):
    from mage_med_backend import demo
    from mage_med_evaluation.reliability import _choose_port

    monkeypatch.setattr(demo, "port", lambda: 50000)
    with pytest.raises(RuntimeError, match="probe_port_allocation_failed"):
        _choose_port({50000})
