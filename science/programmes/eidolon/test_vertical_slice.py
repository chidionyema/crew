"""Cross-repository fixture: commission -> coaching -> replay -> measurement -> KARMA.

Set RESEARCH_ENGINE_PATH and HERMES_V2_PATH to sibling checkouts. The test is skipped
when those optional integration checkouts are absent, never replaced by a mock pass.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

RESEARCH = os.environ.get("RESEARCH_ENGINE_PATH")
HERMES = os.environ.get("HERMES_V2_PATH")
pytestmark = pytest.mark.skipif(not RESEARCH or not HERMES, reason="sibling integration checkouts not supplied")


def test_institutional_coaching_vertical_slice(tmp_path):
    sys.path.insert(0, RESEARCH)
    sys.path.insert(0, HERMES)
    from engine.commission import CommissionStatus, CommissionStore, ResourceEnvelope
    from otto.interloper.capture import candidate_coaching_principle, karma_receipts
    from otto.interloper.session import InterloperSession, InterventionKind

    class Harness:
        def deliver(self, _intervention): return True
        def pause(self): return True
        def resume(self): return True
        def stop(self): return True

    store = CommissionStore(tmp_path / "vertical.db")
    commission = store.propose("eidolon", "founder", "test participatory coaching")
    commission = store.authorise(
        commission.id, "founder", [ResourceEnvelope("compute_seconds", 10)], founder=True
    )
    store.register_programme(commission.id, "eidolon", ["intervention-replay-v1"])
    commission = store.transition(commission.id, CommissionStatus.ACTIVE, commission.revision, "founder", founder=True)
    experiment_id, design_digest = store.freeze_experiment(
        commission.id,
        {"research_question": "Can coaching transfer?", "arms": [{"id": "control"}, {"id": "coached"}],
         "primary_metrics": [{"name": "task_success"}], "stopping_rules": ["fixture complete"]},
    )
    store.approve_experiment(experiment_id, design_digest, founder=True)
    reservation = store.reserve(commission.id, experiment_id, "compute_seconds", 2, "vertical-reservation")

    session = InterloperSession("run:eidolon:vertical", "founder", Harness())
    session.acknowledge_monitoring("agent-fixture")
    session.observe("strategy_summary", "Explore serially")
    intervention = session.intervene(
        "founder", InterventionKind.REDIRECT, "Compare common structure", session.state_digest, "vertical-intervention"
    )
    session.acknowledge(intervention.id, "Parallel structural comparison")
    session.observe("strategy_summary", "Parallel structural comparison", intervention_id=intervention.id)
    case = session.replay_case(intervention.id)

    root = Path(__file__).resolve().parent
    schema = json.loads((root / "intervention-replay-v1.schema.json").read_text())
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(schema).validate(case)

    spec = importlib.util.spec_from_file_location("replay_measurement", root / "intervention_replay.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    measurement = module.measure_paired_effect(
        {"held-out-a": 0.5, "held-out-b": 0.6}, {"held-out-a": 0.7, "held-out-b": 0.8},
        direction="maximise", evidence_ref=case["case_digest"],
    )
    session.record_outcome(
        intervention.id, {"effectiveness": measurement["effectiveness"], "evidence_digest": case["case_digest"]}
    )
    measured_case = session.replay_case(intervention.id)
    principle = candidate_coaching_principle(measured_case)
    receipts = karma_receipts(
        measured_case, agent_urn="agent:fixture", provider="fixture", model_revision="v1",
        recorded_at="2026-11-30T12:00:00+00:00",
    )
    store.commit_actual(reservation.id, 2, "vertical-actual")

    assert measurement["effectiveness"] == "improved"
    assert principle["status"] == "candidate_unverified"
    assert principle["production_authority"] is False
    assert [r["kind"] for r in receipts] == ["INSTRUCTION_ACCEPTED", "YIELD_SUBMITTED"]
    assert store.headroom(commission.id, "compute_seconds") == 8
