"""Distillation packaging unit tests — run with: py tests/test_distill.py

Plain functions, no test framework. A freshly-initialised SoftmaxClassifier is
the teacher — no mock file, no DB, no simulate run.
"""
from __future__ import annotations

import os
import sys
from dataclasses import fields, replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cloud.distill import (  # noqa: E402
    ModelPackage,
    _validate_package,
    distill,
    package_from_dict,
    package_to_dict,
)
from federated.model import SoftmaxClassifier  # noqa: E402

REQUIRED_FIELDS = [
    "schema_version", "model_version", "source_model_version", "created_at",
    "creation_round", "n_features", "n_classes", "n_params", "W", "b",
    "agreement", "inference_ms", "latency_budget_ms", "meets_latency_budget",
    "temperature", "pool_size", "epochs",
]


def _teacher():
    return SoftmaxClassifier(seed=7)


# --------------------------------------------------------------------------- #
# Test 1 — distill() returns a fully-populated ModelPackage
# --------------------------------------------------------------------------- #
def test_distill_returns_package():
    _student, report, pkg = distill(_teacher())

    assert isinstance(pkg, ModelPackage)
    for name in REQUIRED_FIELDS:
        assert name in {f.name for f in fields(pkg)}, f"missing field {name!r}"

    assert pkg.schema_version == "1.0"
    assert pkg.model_version == "v1.0.0"
    assert pkg.source_model_version == "v1.0.0"
    assert pkg.n_features == 143
    assert pkg.n_classes == 11
    assert pkg.n_params == 1584
    assert len(pkg.W) == pkg.n_classes
    assert all(len(row) == pkg.n_features for row in pkg.W)
    assert len(pkg.b) == pkg.n_classes
    assert 0.0 <= pkg.agreement <= 1.0
    assert pkg.inference_ms > 0
    assert pkg.meets_latency_budget is True
    assert pkg.pool_size == 4000
    assert pkg.epochs == 40
    assert pkg.temperature == report.temperature


# --------------------------------------------------------------------------- #
# Test 2 — package_to_dict -> package_from_dict round trip preserves everything
# --------------------------------------------------------------------------- #
def test_package_round_trip():
    _student, _report, pkg = distill(_teacher())

    d = package_to_dict(pkg)
    # Documented schema shape: nested architecture / weights / metrics blocks.
    assert set(d) == {"schema_version", "model_version",
                      "source_model_version", "created_at", "creation_round",
                      "architecture", "weights", "metrics"}
    assert set(d["architecture"]) == {"n_features", "n_classes", "n_params"}
    assert set(d["weights"]) == {"W", "b"}
    assert set(d["metrics"]) == {"student_teacher_agreement", "inference_ms",
                                 "latency_budget_ms", "meets_latency_budget",
                                 "distillation_temperature", "pool_size",
                                 "epochs"}

    restored = package_from_dict(d)
    assert restored == pkg, "round-trip must preserve the package exactly"


# --------------------------------------------------------------------------- #
# Test 3 — same teacher + same seed -> identical student weights
# --------------------------------------------------------------------------- #
def test_package_is_reproducible():
    teacher = _teacher()
    _s1, _r1, pkg1 = distill(teacher, seed=0)
    _s2, _r2, pkg2 = distill(teacher, seed=0)

    assert pkg1.W == pkg2.W
    assert pkg1.b == pkg2.b
    assert pkg1.agreement == pkg2.agreement


# --------------------------------------------------------------------------- #
# Test 4 — a student that misses the latency gate is never published
# --------------------------------------------------------------------------- #
def test_latency_gate_enforced():
    _student, _report, pkg = distill(_teacher())
    failed = replace(pkg, inference_ms=9999.0, meets_latency_budget=False)

    raised = False
    try:
        _validate_package(failed)
    except ValueError as exc:
        raised = True
        assert "does not meet latency budget" in str(exc), f"unexpected: {exc}"
    assert raised, "expected ValueError for a latency-gate failure"


# --------------------------------------------------------------------------- #
# Test 5 — creation_round propagates into the package
# --------------------------------------------------------------------------- #
def test_creation_round_propagates():
    _s, _r, pkg = distill(_teacher(), creation_round=15)
    assert pkg.creation_round == 15

    _s2, _r2, pkg2 = distill(_teacher())
    assert pkg2.creation_round == 0  # default: no rounds


def main():
    tests = [
        test_distill_returns_package,
        test_package_round_trip,
        test_package_is_reproducible,
        test_latency_gate_enforced,
        test_creation_round_propagates,
    ]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed")


if __name__ == "__main__":
    main()