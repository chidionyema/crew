from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("intervention_replay", ROOT / "intervention_replay.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
measure_paired_effect = MODULE.measure_paired_effect
assess_generalisation = MODULE.assess_generalisation


def test_paired_improvement_is_measured_without_claiming_significance():
    result = measure_paired_effect(
        {"a": 0.4, "b": 0.6}, {"a": 0.7, "b": 0.8}, direction="maximise", evidence_ref="run:fixture"
    )
    assert result["effectiveness"] == "improved"
    assert result["paired_subjects"] == 2
    assert result["statistical_significance"] == "not_estimated"
    assert result["independently_verified"] is False


def test_minimise_direction_and_minimum_effect():
    improved = measure_paired_effect(
        {"a": 10, "b": 12}, {"a": 7, "b": 9}, direction="minimise", minimum_effect=2,
        evidence_ref="run:latency",
    )
    unchanged = measure_paired_effect(
        {"a": 10}, {"a": 9}, direction="minimise", minimum_effect=2, evidence_ref="run:noise"
    )
    assert improved["effectiveness"] == "improved"
    assert unchanged["effectiveness"] == "unchanged"


def test_regression_is_retained():
    result = measure_paired_effect(
        {"a": 0.8}, {"a": 0.3}, direction="maximise", evidence_ref="run:regression"
    )
    assert result["effectiveness"] == "regressed"


def test_unpaired_subjects_are_inconclusive_not_dropped():
    result = measure_paired_effect(
        {"a": 1, "b": 2}, {"a": 3}, direction="maximise", evidence_ref="run:missing"
    )
    assert result["effectiveness"] == "inconclusive"
    assert result["missing_subjects"] == ["b"]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "1"])
def test_invalid_measurements_fail_closed(bad):
    with pytest.raises(ValueError):
        measure_paired_effect({"a": 1}, {"a": bad}, direction="maximise", evidence_ref="run:bad")


def test_generalisation_requires_multiple_models_and_domains():
    measurements = [
        {"model": "model-a", "domain": "research", "effectiveness": "improved"},
        {"model": "model-b", "domain": "engineering", "effectiveness": "improved"},
    ]
    result = assess_generalisation(measurements)
    assert result["status"] == "candidate_generalisation_observed"
    assert result["independently_verified"] is False
    assert result["production_authority"] is False


def test_single_domain_or_regression_does_not_generalise():
    single = assess_generalisation([
        {"model": "model-a", "domain": "research", "effectiveness": "improved"},
        {"model": "model-b", "domain": "research", "effectiveness": "improved"},
    ])
    regression = assess_generalisation([
        {"model": "model-a", "domain": "research", "effectiveness": "improved"},
        {"model": "model-b", "domain": "engineering", "effectiveness": "regressed"},
    ])
    assert single["status"] == "not_established"
    assert regression["status"] == "not_established"


def test_programme_registration_and_replay_schema_are_machine_readable():
    jsonschema = pytest.importorskip("jsonschema")
    programme = (ROOT / "programme.yaml").read_text()
    assert "private_reasoning_capture: false" in programme
    assert "intervention-replay-v1" in programme
    schema = json.loads((ROOT / "intervention-replay-v1.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    case = {
        "schema": "eidolon.intervention-replay.v1",
        "session_id": "12345678-1234-5678-1234-567812345678",
        "run_ref": "run:fixture",
        "intervention": {
            "id": "12345678-1234-5678-1234-567812345678", "kind": "redirect",
            "instruction": "Compare in parallel", "observed_state_digest": "a" * 64,
            "status": "applied", "outcome": None,
        },
        "before_observations": [], "after_observations": [],
        "scientific_verdict": "unmeasured", "case_digest": "b" * 64,
    }
    jsonschema.Draft202012Validator(schema).validate(case)
