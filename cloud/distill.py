"""Knowledge distillation — cloud teacher -> on-device student (Pipeline step 10).

Technologies.pdf: teacher-student distillation so "the cloud model [can] be
larger/more capable without breaking device constraints" while the distilled
student meets the <=200-500ms latency target. The teacher is the aggregated
global model (optionally sharpened with cloud population patterns); the student
is trained to match the teacher's *soft* probability outputs over a synthetic
feature pool (no raw user data needed), then pushed to devices on next sync.

The distilled student is packaged as a self-contained ModelPackage — JSON-
serialisable (weights as float32 nested lists), versioned, validated against a
latency gate before it is ever handed to the app layer.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime

import numpy as np

import config
from edge.features import FEATURE_DIM
from federated.model import SoftmaxClassifier, _softmax

SCHEMA_VERSION = "1.0"


@dataclass
class DistillReport:
    agreement: float           # student-teacher top-1 agreement on the pool
    inference_ms: float        # per-transaction latency on this machine
    temperature: float


@dataclass
class ModelPackage:
    """Complete, self-contained description of one distilled model."""
    schema_version:       str
    model_version:        str
    source_model_version: str
    created_at:           str
    creation_round:       int
    n_features:           int
    n_classes:            int
    n_params:             int
    W:                    list   # nested list of floats (n_classes x n_features)
    b:                    list   # flat list of floats (n_classes)
    agreement:            float
    inference_ms:         float
    latency_budget_ms:    int
    meets_latency_budget: bool
    temperature:          float
    pool_size:            int
    epochs:               int


def package_to_dict(pkg: ModelPackage) -> dict:
    """JSON-serialisable dict in a fixed key order (deterministic bytes).

    Schema:
        {schema_version, model_version, source_model_version, created_at,
         creation_round, architecture{...}, weights{W,b}, metrics{...}}
    """
    return {
        "schema_version": pkg.schema_version,
        "model_version": pkg.model_version,
        "source_model_version": pkg.source_model_version,
        "created_at": pkg.created_at,
        "creation_round": pkg.creation_round,
        "architecture": {
            "n_features": pkg.n_features,
            "n_classes": pkg.n_classes,
            "n_params": pkg.n_params,
        },
        "weights": {
            "W": pkg.W,
            "b": pkg.b,
        },
        "metrics": {
            "student_teacher_agreement": pkg.agreement,
            "inference_ms": pkg.inference_ms,
            "latency_budget_ms": pkg.latency_budget_ms,
            "meets_latency_budget": pkg.meets_latency_budget,
            "distillation_temperature": pkg.temperature,
            "pool_size": pkg.pool_size,
            "epochs": pkg.epochs,
        },
    }


def package_from_dict(d: dict) -> ModelPackage:
    """Reconstruct a ModelPackage from a package_to_dict()-produced dict."""
    arch = d["architecture"]
    weights = d["weights"]
    metrics = d["metrics"]
    return ModelPackage(
        schema_version=d["schema_version"],
        model_version=d["model_version"],
        source_model_version=d["source_model_version"],
        created_at=d["created_at"],
        creation_round=d["creation_round"],
        n_features=arch["n_features"],
        n_classes=arch["n_classes"],
        n_params=arch["n_params"],
        W=weights["W"],
        b=weights["b"],
        agreement=metrics["student_teacher_agreement"],
        inference_ms=metrics["inference_ms"],
        latency_budget_ms=metrics["latency_budget_ms"],
        meets_latency_budget=metrics["meets_latency_budget"],
        temperature=metrics["distillation_temperature"],
        pool_size=metrics["pool_size"],
        epochs=metrics["epochs"],
    )


def _validate_package(pkg: ModelPackage) -> None:
    """Gate the package before it reaches the app layer. Raises ValueError."""
    if pkg.schema_version != SCHEMA_VERSION:
        raise ValueError(f"unsupported package schema: {pkg.schema_version!r}")
    if not isinstance(pkg.model_version, str) or not pkg.model_version:
        raise ValueError("model_version must be a non-empty string")
    if type(pkg.creation_round) is not int or pkg.creation_round < 0:
        raise ValueError("creation_round must be a non-negative integer "
                         "(0 = no rounds, valid edge case)")
    if pkg.n_features != FEATURE_DIM:
        raise ValueError(f"n_features must equal FEATURE_DIM ({FEATURE_DIM})")
    if pkg.n_classes != config.N_CLASSES:
        raise ValueError(f"n_classes must equal config.N_CLASSES "
                         f"({config.N_CLASSES})")
    expected_params = pkg.n_features * pkg.n_classes + pkg.n_classes
    if pkg.n_params != expected_params:
        raise ValueError(f"n_params must equal {expected_params}")

    if not isinstance(pkg.W, list) or len(pkg.W) != pkg.n_classes \
            or any(not isinstance(row, list) or len(row) != pkg.n_features
                   for row in pkg.W):
        raise ValueError("W must be a list of n_classes rows, each with "
                         "n_features elements")
    if not isinstance(pkg.b, list) or len(pkg.b) != pkg.n_classes:
        raise ValueError(f"b must be a list of length {pkg.n_classes}")

    if not isinstance(pkg.agreement, (int, float)) \
            or isinstance(pkg.agreement, bool) \
            or not (0.0 <= pkg.agreement <= 1.0):
        raise ValueError("agreement must be a float in [0.0, 1.0]")
    if not isinstance(pkg.inference_ms, (int, float)) \
            or isinstance(pkg.inference_ms, bool) or pkg.inference_ms <= 0:
        raise ValueError("inference_ms must be a positive float")
    if not pkg.meets_latency_budget:
        raise ValueError("distilled student does not meet latency budget")


def _feature_pool(n: int, seed: int = 0) -> np.ndarray:
    """Synthetic, label-free feature vectors spanning the input space."""
    dense = 10
    assert FEATURE_DIM >= dense + config.VENDOR_HASH_DIM + len(config.CHANNELS), \
        "FEATURE_DIM too small for categorical embeddings"
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, size=(n, FEATURE_DIM))
    # Match the sparse one-hot structure of real features (vendor + channel).
    X[:, dense:] = 0.0
    for i in range(n):
        X[i, dense + rng.integers(0, config.VENDOR_HASH_DIM)] = 1.0
        ch = dense + config.VENDOR_HASH_DIM + rng.integers(0, len(config.CHANNELS))
        X[i, ch] = 1.0
    return X


def distill(teacher: SoftmaxClassifier, *, creation_round: int = 0,
            source_model_version: str = config.MODEL_VERSION,
            temperature: float = 3.0, pool_size: int = 4000,
            epochs: int = 40, lr: float = 0.5,
            seed: int = 0) -> tuple[SoftmaxClassifier, DistillReport, ModelPackage]:
    """Train a student to mimic the teacher; return the student, a report and
    the validated, serialisable ModelPackage."""
    X = _feature_pool(pool_size, seed)
    soft_targets = _softmax(teacher.logits(X) / temperature)

    student = SoftmaxClassifier(seed=seed + 1)
    n = X.shape[0]
    rng = np.random.default_rng(seed)
    for _ in range(epochs):
        order = rng.permutation(n)
        for start in range(0, n, 128):
            idx = order[start:start + 128]
            xb, tb = X[idx], soft_targets[idx]
            probs = _softmax(student.logits(xb) / temperature)
            grad = (probs - tb) / len(idx)
            student.W -= lr * (xb.T @ grad) * temperature
            student.b -= lr * grad.sum(axis=0) * temperature

    agreement = float((student.predict(X) == teacher.predict(X)).mean())

    # Latency: distilled student inference for a single transaction.
    probe = X[:1]
    t0 = time.perf_counter()
    for _ in range(200):
        student.predict(probe)
    inference_ms = (time.perf_counter() - t0) / 200 * 1000

    report = DistillReport(agreement=agreement,
                           inference_ms=inference_ms,
                           temperature=temperature)

    # Package the student: float32 weights keep the JSON payload ~6 KB.
    pkg = ModelPackage(
        schema_version=SCHEMA_VERSION,
        model_version=config.MODEL_VERSION,
        source_model_version=source_model_version,
        created_at=datetime.now().isoformat(timespec="seconds"),
        creation_round=creation_round,
        n_features=student.n_features,
        n_classes=student.n_classes,
        n_params=student.n_params,
        W=student.W.T.astype(np.float32).tolist(),
        b=student.b.astype(np.float32).tolist(),
        agreement=agreement,
        inference_ms=inference_ms,
        latency_budget_ms=config.GATE_MAX_LATENCY_MS,
        meets_latency_budget=inference_ms <= config.GATE_MAX_LATENCY_MS,
        temperature=temperature,
        pool_size=pool_size,
        epochs=epochs,
    )
    _validate_package(pkg)

    return student, report, pkg