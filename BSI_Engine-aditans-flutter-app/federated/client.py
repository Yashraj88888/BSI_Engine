"""Federated client wrapper (Flower `NumPyClient` equivalent).

Holds a reference to one device's *local* training tensors (features + labels
that never leave the phone) and knows how to run a local round: receive global
weights, train, clip the delta, and — in the default "distributed" DP_MODE —
add this client's share of the Gaussian noise before the delta ever leaves the
device (see federated/dp.py:local_gaussian_noise). It also performs federated
*evaluation*: scoring a dispatched model against its own held-out split and
returning only the aggregate accuracy/confusion-matrix, never the features.
"""
from __future__ import annotations

import hashlib

import numpy as np

import config
from federated import dp
from federated.model import SoftmaxClassifier


class FLClient:
    def __init__(self, device_id: str, X: np.ndarray, y: np.ndarray,
                X_val: np.ndarray | None = None, y_val: np.ndarray | None = None):
        self.device_id = device_id
        self.X = X
        self.y = y
        self.X_val = X_val if X_val is not None else X[:0]
        self.y_val = y_val if y_val is not None else y[:0]
        # A PERSISTENT generator, advanced round after round (never reseeded),
        # so successive noise draws are genuinely independent — reseeding
        # per-round from a (server_seed + round_idx)-style formula can make
        # consecutive rounds' seed ranges overlap and quietly reuse the same
        # underlying noise vectors, turning zero-mean noise into a systematic
        # per-round drift. Seeded deterministically from device_id so runs
        # stay reproducible.
        seed = int(hashlib.md5(device_id.encode("utf-8")).hexdigest(), 16) % (2**32)
        self._noise_rng = np.random.default_rng(seed)

    @property
    def n_examples(self) -> int:
        return self.X.shape[0]

    @property
    def n_val(self) -> int:
        return self.X_val.shape[0]

    def local_update(self, global_flat: np.ndarray, *, round_seed: int,
                     n_participants: int | None = None
                     ) -> tuple[np.ndarray, int]:
        """Train locally from the global weights and return the *clipped*
        (and, in "distributed" DP_MODE, already-noised) weight delta plus the
        local example count (for weighted FedAvg)."""
        model = SoftmaxClassifier()
        model.set_flat(global_flat.copy())
        model.train(
            self.X, self.y,
            epochs=config.LOCAL_EPOCHS,
            lr=config.LOCAL_LR,
            batch=config.LOCAL_BATCH,
            seed=round_seed,
        )
        delta = model.get_flat() - global_flat
        delta = dp.clip_delta(delta, config.DP_CLIP_NORM)

        if (config.DP_MODE == "distributed" and n_participants
                and config.DP_NOISE_MULTIPLIER > 0):
            # Noise added HERE, before the delta ever leaves the device, drawn
            # from this client's own persistent (never-reseeded) generator.
            delta = delta + dp.local_gaussian_noise(
                delta.shape, config.DP_CLIP_NORM, config.DP_NOISE_MULTIPLIER,
                n_participants, self._noise_rng,
            )
        return delta, self.n_examples


    def evaluate(self, global_flat: np.ndarray) -> tuple[float, int, np.ndarray]:
        """Federated evaluation: score the dispatched global model against
        this device's own held-out split. Only the accuracy, the example
        count and an n_classes x n_classes confusion matrix — all aggregates —
        ever leave the device; the validation features themselves never do."""
        n_classes = config.N_CLASSES
        cm = np.zeros((n_classes, n_classes), dtype=np.int64)
        if self.n_val == 0:
            return 0.0, 0, cm
        model = SoftmaxClassifier()
        model.set_flat(global_flat)
        preds = model.predict(self.X_val)
        for t, p in zip(self.y_val, preds):
            cm[t, p] += 1
        acc = float((preds == self.y_val).mean())
        return acc, self.n_val, cm

