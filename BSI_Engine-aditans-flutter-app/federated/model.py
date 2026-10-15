"""Shared federated model: multinomial (softmax) logistic-regression classifier.

Chosen over a tree model (XGBoost) for the *federated* task because gradient
based FedAvg needs differentiable, averageable parameters (weights + biases) —
exactly the "weight deltas" the pipeline transmits. It is tiny (FEATURE_DIM x
N_CLASSES) so it distils trivially to an on-device student and meets the
<=200-500ms latency target.

The same backbone can be extended to the shared-encoder multi-task variant from
Technologies.pdf (category + anomaly + forecast heads); here we keep the
category head, with anomaly/forecast handled by dedicated on-device modules.
"""
from __future__ import annotations

import numpy as np

import config
from edge.features import FEATURE_DIM


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


class SoftmaxClassifier:
    """A linear softmax classifier with an explicit flat-parameter interface
    for federated averaging."""

    def __init__(self, n_features: int = FEATURE_DIM,
                 n_classes: int = config.N_CLASSES, seed: int = 0):
        self.n_features = n_features
        self.n_classes = n_classes
        rng = np.random.default_rng(seed)
        # Small random init keeps every device starting from the same point
        # when seeded identically by the server.
        self.W = rng.normal(0, 0.01, size=(n_features, n_classes))
        self.b = np.zeros(n_classes)

    # ---- parameter (de)serialisation for FL transport ---------------------- #
    def get_flat(self) -> np.ndarray:
        return np.concatenate([self.W.ravel(), self.b.ravel()])

    def set_flat(self, flat: np.ndarray) -> None:
        n_w = self.n_features * self.n_classes
        self.W = flat[:n_w].reshape(self.n_features, self.n_classes)
        self.b = flat[n_w:].reshape(self.n_classes)

    @property
    def n_params(self) -> int:
        return self.n_features * self.n_classes + self.n_classes

    # ---- inference --------------------------------------------------------- #
    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return _softmax(X @ self.W + self.b)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.predict_proba(X).argmax(axis=1)

    def logits(self, X: np.ndarray) -> np.ndarray:
        return X @ self.W + self.b

    # ---- local training (on-device, step 3) -------------------------------- #
    def train(self, X: np.ndarray, y: np.ndarray, *, epochs: int,
              lr: float, batch: int, l2: float = 1e-4,
              seed: int = 0) -> None:
        """Mini-batch SGD on the local device's own data."""
        n = X.shape[0]
        if n == 0:
            return
        rng = np.random.default_rng(seed)
        Y = np.eye(self.n_classes)[y]
        for _ in range(epochs):
            order = rng.permutation(n)
            for start in range(0, n, batch):
                idx = order[start:start + batch]
                xb, yb = X[idx], Y[idx]
                probs = _softmax(xb @ self.W + self.b)
                grad = probs - yb                       # d(loss)/d(logits)
                gW = xb.T @ grad / len(idx) + l2 * self.W
                gb = grad.mean(axis=0)
                self.W -= lr * gW
                self.b -= lr * gb

    def accuracy(self, X: np.ndarray, y: np.ndarray) -> float:
        if X.shape[0] == 0:
            return 0.0
        return float((self.predict(X) == y).mean())

    def clone(self) -> "SoftmaxClassifier":
        m = SoftmaxClassifier(self.n_features, self.n_classes)
        m.set_flat(self.get_flat().copy())
        return m
