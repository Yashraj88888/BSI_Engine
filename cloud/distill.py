"""Knowledge distillation — cloud teacher -> on-device student (Pipeline step 10).

Technologies.pdf: teacher-student distillation so "the cloud model [can] be
larger/more capable without breaking device constraints" while the distilled
student meets the <=200-500ms latency target. The teacher is the aggregated
global model (optionally sharpened with cloud population patterns); the student
is trained to match the teacher's *soft* probability outputs over a synthetic
feature pool (no raw user data needed), then pushed to devices on next sync.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

import config
from edge.features import FEATURE_DIM
from federated.model import SoftmaxClassifier, _softmax


@dataclass
class DistillReport:
    agreement: float           # student-teacher top-1 agreement on the pool
    inference_ms: float        # per-transaction latency on this machine
    temperature: float


def _feature_pool(n: int, seed: int = 0) -> np.ndarray:
    """Synthetic, label-free feature vectors spanning the input space."""
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, size=(n, FEATURE_DIM))
    # Match the sparse one-hot structure of real features (vendor + channel).
    dense = 10
    X[:, dense:] = 0.0
    for i in range(n):
        X[i, dense + rng.integers(0, config.VENDOR_HASH_DIM)] = 1.0
        ch = dense + config.VENDOR_HASH_DIM + rng.integers(0, len(config.CHANNELS))
        X[i, ch] = 1.0
    return X


def distill(teacher: SoftmaxClassifier, *, temperature: float = 3.0,
            pool_size: int = 4000, epochs: int = 40,
            lr: float = 0.5, seed: int = 0) -> tuple[SoftmaxClassifier, DistillReport]:
    """Train a student to mimic the teacher; return the student + a report."""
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

    return student, DistillReport(agreement=agreement,
                                  inference_ms=inference_ms,
                                  temperature=temperature)
