"""Federated client wrapper (Flower `NumPyClient` equivalent).

Holds a reference to one device's *local* training tensors (features + labels
that never leave the phone) and knows how to run a local round: receive global
weights, train, clip the delta. Local DP noise could be applied here (LDP);
this prototype defers noising to the server (central DP), matching the
Technologies.pdf choice.
"""
from __future__ import annotations

import numpy as np

import config
from federated import dp
from federated.model import SoftmaxClassifier


class FLClient:
    def __init__(self, device_id: str, X: np.ndarray, y: np.ndarray):
        self.device_id = device_id
        self.X = X
        self.y = y

    @property
    def n_examples(self) -> int:
        return self.X.shape[0]

    def local_update(self, global_flat: np.ndarray, *, round_seed: int
                     ) -> tuple[np.ndarray, int]:
        """Train locally from the global weights and return the *clipped*
        weight delta plus the local example count (for weighted FedAvg)."""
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
        return delta, self.n_examples
