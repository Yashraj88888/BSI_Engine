"""Secure aggregation via pairwise masking (SecAgg+ emulation).

Pipeline.pdf step 6: "Combine updates via SecAgg+ so no individual update is
ever visible in the clear." Each ordered pair of participating clients derives a
shared random mask from a common seed. Client i adds +mask for every peer with a
higher id and -mask for every peer with a lower id. When the server sums all
masked updates the pairwise masks cancel exactly, so the server recovers the
true sum while every individual upload looks like uniform noise.

This is a faithful, inspectable model of the protocol (real SecAgg+ adds a
Diffie-Hellman key-agreement + Shamir secret-sharing dropout-recovery layer that
we stub with seeded PRNGs).
"""
from __future__ import annotations

import numpy as np


def _pair_seed(base_seed: int, i: int, j: int) -> int:
    """Deterministic shared seed for the unordered pair {i, j}."""
    a, b = (i, j) if i < j else (j, i)
    return (base_seed * 1_000_003 + a * 9973 + b) & 0x7FFFFFFF


def pair_mask(base_seed: int, i: int, j: int, dim: int) -> np.ndarray:
    rng = np.random.default_rng(_pair_seed(base_seed, i, j))
    return rng.normal(0.0, 1.0, size=dim)


def apply_masks(update: np.ndarray, client_idx: int, all_indices: list[int],
                base_seed: int) -> np.ndarray:
    """Return the masked update client `client_idx` would upload."""
    masked = update.astype(np.float64).copy()
    for other in all_indices:
        if other == client_idx:
            continue
        m = pair_mask(base_seed, client_idx, other, update.shape[0])
        masked += m if other > client_idx else -m
    return masked


def secure_sum(masked_updates: dict[int, np.ndarray]) -> np.ndarray:
    """Server-side: sum masked uploads. Pairwise masks cancel, revealing only
    the aggregate."""
    return np.sum(list(masked_updates.values()), axis=0)
