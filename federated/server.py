"""Federated server — orchestrates the 11-step training round (Pipeline.pdf).

Responsibilities:
  1. Stratified client selection (region-balanced, Infrastructure section).
  2. Model dispatch of current global weights.
  3. Trigger local training on each participant.
  4. (clipping happens client-side)
  5-6. Secure upload + SecAgg+ aggregation (masks cancel).
  7. Central DP Gaussian noise on the aggregate + RDP budget accounting.
  8. Global update.
  9. Evaluation gate (accuracy / privacy budget).
Distillation (10) and rollout (11) are handled by the cloud + device layers.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

import numpy as np

import config
from federated import dp, secure_agg
from federated.client import FLClient
from federated.model import SoftmaxClassifier


@dataclass
class RoundReport:
    round: int
    participants: list[str]
    regions: dict[str, int]
    global_accuracy: float
    epsilon: float
    delta: float
    gate_passed: bool
    notes: str = ""
    # Per-participant transmitted-update metadata (the "weights and biases sent"
    # to the central model — clipped deltas, never raw data).
    updates: list[dict] = field(default_factory=list)


@dataclass
class FLServer:
    clients: dict[str, FLClient]
    client_region: dict[str, str]
    X_val: np.ndarray
    y_val: np.ndarray
    seed: int = config.RANDOM_SEED

    global_model: SoftmaxClassifier = field(init=False)
    accountant: dp.RDPAccountant = field(init=False)
    history: list[RoundReport] = field(default_factory=list)

    def __post_init__(self):
        self.global_model = SoftmaxClassifier(seed=self.seed)
        self._rng = random.Random(self.seed)
        self._np_rng = np.random.default_rng(self.seed)
        q = min(1.0, config.CLIENTS_PER_ROUND / max(1, len(self.clients)))
        self.accountant = dp.RDPAccountant(
            sampling_rate=q,
            noise_multiplier=config.DP_NOISE_MULTIPLIER,
            delta=config.DP_DELTA,
        )

    # ---- step 1: stratified client selection ------------------------------ #
    def _select_clients(self) -> list[str]:
        by_region: dict[str, list[str]] = {}
        for cid, region in self.client_region.items():
            by_region.setdefault(region, []).append(cid)
        for lst in by_region.values():
            self._rng.shuffle(lst)

        selected: list[str] = []
        regions = list(by_region.keys())
        self._rng.shuffle(regions)
        # Round-robin across regions until we hit the target (keeps the sample
        # region-balanced instead of dominated by the largest region).
        i = 0
        while len(selected) < config.CLIENTS_PER_ROUND and any(by_region.values()):
            region = regions[i % len(regions)]
            if by_region[region]:
                selected.append(by_region[region].pop())
            i += 1
        return selected

    # ---- one full round --------------------------------------------------- #
    def run_round(self, round_idx: int) -> RoundReport:
        participants = self._select_clients()
        global_flat = self.global_model.get_flat()
        base_seed = self.seed * 131 + round_idx

        # steps 3-4: local training + clipping.
        deltas: dict[int, np.ndarray] = {}
        update_meta: list[dict] = []
        n_w = self.global_model.n_features * self.global_model.n_classes
        for local_idx, cid in enumerate(participants):
            delta, n_ex = self.clients[cid].local_update(
                global_flat, round_seed=base_seed + local_idx
            )
            deltas[local_idx] = delta
            # Capture what this phone transmits: the weight-matrix delta and the
            # bias-vector delta (clipped, DP-bounded) — never raw transactions.
            update_meta.append({
                "device": cid,
                "region": self.client_region.get(cid, "-"),
                "n_examples": int(n_ex),
                "params_sent": int(delta.shape[0]),
                "weight_delta_l2": round(float(np.linalg.norm(delta[:n_w])), 4),
                "bias_delta_l2": round(float(np.linalg.norm(delta[n_w:])), 4),
                "update_l2": round(float(np.linalg.norm(delta)), 4),
                "bias_delta": [round(float(v), 4) for v in delta[n_w:]],
            })

        indices = list(deltas.keys())

        # steps 5-6: secure upload + aggregation.
        if config.SECURE_AGG_ENABLED:
            masked = {
                idx: secure_agg.apply_masks(deltas[idx], idx, indices, base_seed)
                for idx in indices
            }
            summed = secure_agg.secure_sum(masked)
        else:
            summed = np.sum(list(deltas.values()), axis=0)

        # step 7: central DP noise on the aggregate + budget accounting.
        noise = dp.gaussian_noise(
            summed.shape, config.DP_CLIP_NORM,
            config.DP_NOISE_MULTIPLIER, self._np_rng,
        )
        mean_delta = (summed + noise) / max(1, len(indices))
        self.accountant.step()

        # step 8: global update (FedOpt-style server learning rate).
        self.global_model.set_flat(global_flat + config.SERVER_LR * mean_delta)

        # step 9: evaluation gate.
        acc = self.global_model.accuracy(self.X_val, self.y_val)
        eps = self.accountant.epsilon()
        gate = acc >= config.GATE_MIN_ACCURACY

        region_counts: dict[str, int] = {}
        for cid in participants:
            r = self.client_region[cid]
            region_counts[r] = region_counts.get(r, 0) + 1

        report = RoundReport(
            round=round_idx,
            participants=participants,
            regions=region_counts,
            global_accuracy=acc,
            epsilon=eps,
            delta=config.DP_DELTA,
            gate_passed=bool(gate),
            notes="accuracy gate met" if gate else "below accuracy target",
            updates=update_meta,
        )
        self.history.append(report)
        return report

    def train(self, rounds: int = config.FL_ROUNDS) -> list[RoundReport]:
        for r in range(1, rounds + 1):
            self.run_round(r)
        return self.history
