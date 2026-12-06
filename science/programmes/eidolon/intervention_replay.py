"""Eidolon intervention-replay measurements; pure functions over recorded outcomes."""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import mean
from typing import Any


def _values(record: dict[str, float], label: str) -> dict[str, float]:
    if not isinstance(record, dict) or not record:
        raise ValueError(f"{label} must contain paired subject measurements")
    result = {}
    for subject, value in record.items():
        if not subject or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"invalid measurement for {subject!r}")
        result[subject] = float(value)
    return result


def measure_paired_effect(
    baseline: dict[str, float],
    candidate: dict[str, float],
    *,
    direction: str,
    minimum_effect: float = 0.0,
    evidence_ref: str,
) -> dict[str, Any]:
    """Measure a preregistered primary metric without inventing significance."""
    baseline = _values(baseline, "baseline")
    candidate = _values(candidate, "candidate")
    if direction not in {"maximise", "minimise"} or minimum_effect < 0 or not math.isfinite(minimum_effect):
        raise ValueError("direction and a non-negative finite minimum_effect are required")
    if not evidence_ref.strip():
        raise ValueError("evidence_ref is required")
    missing = sorted(set(baseline) ^ set(candidate))
    if missing:
        return {
            "schema": "optimus.intervention-measurement.v1",
            "effectiveness": "inconclusive",
            "reason": "UNPAIRED_SUBJECTS",
            "missing_subjects": missing,
            "evidence_ref": evidence_ref,
            "independently_verified": False,
        }
    deltas = [candidate[subject] - baseline[subject] for subject in sorted(baseline)]
    raw_effect = mean(deltas)
    directed_effect = raw_effect if direction == "maximise" else -raw_effect
    if directed_effect > minimum_effect:
        effectiveness = "improved"
    elif directed_effect < -minimum_effect:
        effectiveness = "regressed"
    else:
        effectiveness = "unchanged"
    return {
        "schema": "optimus.intervention-measurement.v1",
        "effectiveness": effectiveness,
        "paired_subjects": len(deltas),
        "raw_mean_effect": raw_effect,
        "directed_mean_effect": directed_effect,
        "direction": direction,
        "minimum_effect": minimum_effect,
        "statistical_significance": "not_estimated",
        "evidence_ref": evidence_ref,
        "independently_verified": False,
    }


def assess_generalisation(measurements: list[dict[str, Any]]) -> dict[str, Any]:
    """A cross-model/domain candidate remains unverified until independent review."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for measurement in measurements:
        model = str(measurement.get("model") or "UNKNOWN")
        domain = str(measurement.get("domain") or "UNKNOWN")
        grouped[(model, domain)].append(measurement)
    models = {key[0] for key in grouped} - {"UNKNOWN"}
    domains = {key[1] for key in grouped} - {"UNKNOWN"}
    all_improved = bool(measurements) and all(m.get("effectiveness") == "improved" for m in measurements)
    coverage = len(models) >= 2 and len(domains) >= 2 and all_improved
    return {
        "schema": "eidolon.generalisation-assessment.v1",
        "models": sorted(models),
        "domains": sorted(domains),
        "status": "candidate_generalisation_observed" if coverage else "not_established",
        "independently_verified": False,
        "production_authority": False,
    }
