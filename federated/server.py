"""Federated server — orchestrates the 11-step training round (Pipeline.pdf).

Responsibilities:
  1. Stratified client selection (region-balanced, Infrastructure section).
  2. Model dispatch of current global weights.
  3. Trigger local training on each participant.
  4. Clipping (client-side) + DP_MODE="distributed": noise also added
     client-side, before transmission (see federated/client.py, federated/dp.py).
  5-6. Secure upload + SecAgg+ aggregation (masks cancel).
  7. DP_MODE="central" (legacy): server adds Gaussian noise to the aggregate.
     Either way, the RDP accountant tracks the cumulative privacy budget.
  8. Global update.
  9. Federated evaluation gate: every client scores the new global model on
     its own held-out split and returns only accuracy + a confusion matrix
     (both aggregates) — never validation features. The server sums the
     per-client confusion matrices into one fleet-wide confusion matrix and
     derives accuracy, macro/weighted F1, precision and recall from it.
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
    macro_f1: float = 0.0
    weighted_f1: float = 0.0
    macro_precision: float = 0.0
    macro_recall: float = 0.0
    n_val_examples: int = 0
    # Per-participant transmitted-update metadata (the "weights and biases sent"
    # to the central model — clipped, DP-noised deltas, never raw data).
    updates: list[dict] = field(default_factory=list)


def _confusion_metrics(cm: np.ndarray) -> dict:
    """Precision/recall/F1 (macro + support-weighted) derived from an
    n_classes x n_classes confusion matrix (rows=true, cols=predicted)."""
    tp = np.diag(cm).astype(float)
    support = cm.sum(axis=1).astype(float)
    predicted = cm.sum(axis=0).astype(float)
    fp = predicted - tp
    fn = support - tp
    precision = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=(tp + fp) > 0)
    recall = np.divide(tp, tp + fn, out=np.zeros_like(tp), where=(tp + fn) > 0)
    f1 = np.divide(2 * precision * recall, precision + recall,
                   out=np.zeros_like(tp), where=(precision + recall) > 0)
    total = support.sum()
    present = support > 0
    return {
        "accuracy": float(tp.sum() / total) if total > 0 else 0.0,
        "macro_precision": float(precision[present].mean()) if present.any() else 0.0,
        "macro_recall": float(recall[present].mean()) if present.any() else 0.0,
        "macro_f1": float(f1[present].mean()) if present.any() else 0.0,
        "weighted_f1": float((f1 * support).sum() / total) if total > 0 else 0.0,
    }


@dataclass
class FLServer:
    clients: dict[str, FLClient]
    client_region: dict[str, str]
    seed: int = config.RANDOM_SEED

    global_model: SoftmaxClassifier = field(init=False)
    accountant: dp.RDPAccountant = field(init=False)
    history: list[RoundReport] = field(default_factory=list)

    def __post_init__(self):
        self.global_model = SoftmaxClassifier(seed=self.seed)
        self._rng = random.Random(self.seed)
        self._np_rng = np.random.default_rng(self.seed)
        q = min(1.0, config.CLIENTS_PER_ROUND / max(1, len(self.clients)))
        self.best_accuracy: float = 0.0
        self.best_flat_weights: np.ndarray | None = None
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

    # ---- step 9: federated evaluation --------------------------------------- #
    def _federated_evaluate(self) -> dict:
        """Ask every client to score the CURRENT global model on its own
        held-out split. Only accuracy + a confusion matrix leave each device."""
        global_flat = self.global_model.get_flat()
        n_classes = config.N_CLASSES
        total_cm = np.zeros((n_classes, n_classes), dtype=np.int64)
        n_val_total = 0
        for client in self.clients.values():
            _acc, n_val, cm = client.evaluate(global_flat)
            total_cm += cm
            n_val_total += n_val
        metrics = _confusion_metrics(total_cm)
        metrics["n_val_examples"] = n_val_total
        return metrics

    # ---- one full round --------------------------------------------------- #
    def run_round(self, round_idx: int) -> RoundReport:
        participants = self._select_clients()
        global_flat = self.global_model.get_flat()
        base_seed = self.seed * 131 + round_idx
        n_participants = len(participants)

        # steps 3-4: local training + clipping (+ local DP noise if
        # DP_MODE == "distributed" — added before the delta leaves the device).
        deltas: dict[int, np.ndarray] = {}
        update_meta: list[dict] = []
        n_w = self.global_model.n_features * self.global_model.n_classes
        for local_idx, cid in enumerate(participants):
            delta, n_ex = self.clients[cid].local_update(
                global_flat, round_seed=base_seed + local_idx,
                n_participants=n_participants,
            )
            deltas[local_idx] = delta
            # Capture what this phone transmits: the weight-matrix delta and the
            # bias-vector delta (clipped, DP-noised) — never raw transactions.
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

        # step 7: (legacy "central" mode only) add the remaining Gaussian
        # noise here. In "distributed" mode every client already added its
        # share before transmission, so the aggregate is already fully noised.
        if config.DP_MODE == "central":
            noise = dp.gaussian_noise(
                summed.shape, config.DP_CLIP_NORM,
                config.DP_NOISE_MULTIPLIER, self._np_rng,
            )
            summed = summed + noise
        mean_delta = summed / max(1, len(indices))
        self.accountant.step()

        # step 8: global update (FedOpt-style server learning rate with decay).
        lr_decay = getattr(config, "SERVER_LR_DECAY", 0.95)
        server_lr = config.SERVER_LR * (lr_decay ** (round_idx - 1))
        self.global_model.set_flat(global_flat + server_lr * mean_delta)

        # step 9: federated evaluation + gate.
        eval_metrics = self._federated_evaluate()
        acc = eval_metrics["accuracy"]
        eps = self.accountant.epsilon()
        gate = acc >= config.GATE_MIN_ACCURACY

        if acc > self.best_accuracy:
            self.best_accuracy = acc
            self.best_flat_weights = self.global_model.get_flat().copy()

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
            macro_f1=eval_metrics["macro_f1"],
            weighted_f1=eval_metrics["weighted_f1"],
            macro_precision=eval_metrics["macro_precision"],
            macro_recall=eval_metrics["macro_recall"],
            n_val_examples=eval_metrics["n_val_examples"],
            updates=update_meta,
        )
        self.history.append(report)
        return report

    def train(self, rounds: int = config.FL_ROUNDS) -> list[RoundReport]:
        for r in range(1, rounds + 1):
            self.run_round(r)
        if self.best_flat_weights is not None:
            self.global_model.set_flat(self.best_flat_weights)
        return self.history


def local_only_baseline(clients: dict[str, FLClient], X_val: np.ndarray,
                        y_val: np.ndarray, epochs: int,
                        seed: int = config.RANDOM_SEED) -> dict:
    """DEMO/VALIDATION UTILITY ONLY — not part of the production round above.

    Train each device's model alone, with no federation whatsoever, for the
    same total number of local epochs a device would accumulate across every
    federated round (`epochs = rounds * LOCAL_EPOCHS`), then evaluate on a
    single pooled validation set (built once, centrally, purely for this A/B
    comparison) so every candidate model — federated or solo — is graded on
    the identical yardstick. In production this pooled set would not exist;
    the production gate above uses per-client federated evaluation instead."""
    accs = []
    for i, client in enumerate(clients.values()):
        model = SoftmaxClassifier(seed=seed + i)
        model.train(client.X, client.y, epochs=epochs, lr=config.LOCAL_LR,
                   batch=config.LOCAL_BATCH, seed=seed + i)
        accs.append(model.accuracy(X_val, y_val))
    accs = np.array(accs) if accs else np.zeros(0)
    return {
        "n_devices": len(accs),
        "mean_accuracy": float(accs.mean()) if len(accs) else 0.0,
        "min_accuracy": float(accs.min()) if len(accs) else 0.0,
        "max_accuracy": float(accs.max()) if len(accs) else 0.0,
    }
