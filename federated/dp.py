"""Differential privacy — central DP with a Renyi DP (moments) accountant.

Technologies.pdf choice: "Renyi DP on central seems to be good, in order to
avoid heavy data degradation." We clip each client's weight delta to bound
sensitivity (step 4) and add calibrated Gaussian noise to the *aggregate*
(step 7), then track the cumulative (epsilon, delta) budget across rounds so the
evaluation gate can enforce the reporting-period limit.

The accountant implements the Sampled Gaussian Mechanism RDP bound (Mironov
2017 / Wang et al.), the same analysis Opacus/TF-Privacy use, in pure numpy.
"""
from __future__ import annotations

import math

import numpy as np

# Renyi orders to evaluate the accountant over.
DEFAULT_ORDERS = (
    [1 + x / 10.0 for x in range(1, 100)] + list(range(11, 64))
)


def clip_delta(delta: np.ndarray, clip_norm: float) -> np.ndarray:
    """L2-clip a single client update so ||delta|| <= clip_norm (step 4)."""
    norm = float(np.linalg.norm(delta))
    if norm > clip_norm and norm > 0:
        return delta * (clip_norm / norm)
    return delta


def gaussian_noise(shape, clip_norm: float, noise_multiplier: float,
                   rng: np.random.Generator) -> np.ndarray:
    """Central Gaussian noise added to the summed (masked) update (legacy
    "central" DP_MODE, step 7)."""
    sigma = noise_multiplier * clip_norm
    return rng.normal(0.0, sigma, size=shape)


def local_gaussian_noise(shape, clip_norm: float, noise_multiplier: float,
                         n_participants: int,
                         rng: np.random.Generator) -> np.ndarray:
    """Per-client share of the DP noise, added BEFORE the update leaves the
    device ("distributed" DP_MODE).

    If every one of `n_participants` clients independently draws noise with
    std `sigma_total / sqrt(n_participants)`, the sum of those n iid draws has
    variance `n * (sigma_total/sqrt(n))^2 = sigma_total^2` — exactly the
    variance a single central draw of std `sigma_total` would contribute to
    the aggregate. So splitting the noise across clients this way gives the
    identical (epsilon, delta) guarantee as central DP, while ensuring each
    upload already carries its own calibrated noise before transmission.
    """
    if n_participants <= 0:
        return np.zeros(shape)
    sigma_total = noise_multiplier * clip_norm
    sigma_local = sigma_total / math.sqrt(n_participants)
    return rng.normal(0.0, sigma_local, size=shape)


# --------------------------------------------------------------------------- #
# Renyi DP accountant for the Sampled Gaussian Mechanism
# --------------------------------------------------------------------------- #
def _log_add(a: float, b: float) -> float:
    if a == -math.inf:
        return b
    if b == -math.inf:
        return a
    if a < b:
        a, b = b, a
    return a + math.log1p(math.exp(b - a))


def _log_sub(a: float, b: float) -> float:
    if b == -math.inf:
        return a
    if a <= b:
        return -math.inf
    return a + math.log1p(-math.exp(b - a))


def _log_comb(n: int, k: int) -> float:
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1))


def _log_a_int(q: float, sigma: float, alpha: int) -> float:
    """log(A_alpha) for integer order alpha."""
    log_a = -math.inf
    for i in range(alpha + 1):
        log_coef = (
            _log_comb(alpha, i)
            + i * math.log(q)
            + (alpha - i) * math.log(1 - q)
        )
        s = log_coef + (i * i - i) / (2.0 * sigma * sigma)
        log_a = _log_add(log_a, s)
    return float(log_a)


def _rdp_single(q: float, sigma: float, alpha: float) -> float:
    """RDP at order alpha for one Sampled Gaussian step."""
    if q == 0:
        return 0.0
    if q == 1.0:
        return alpha / (2.0 * sigma * sigma)
    if float(alpha).is_integer():
        return _log_a_int(q, sigma, int(alpha)) / (alpha - 1)
    # Fractional orders: fall back to the (looser) integer bound around alpha.
    lo, hi = math.floor(alpha), math.ceil(alpha)
    return max(_log_a_int(q, sigma, int(hi)) / (hi - 1), 0.0)


def compute_rdp(q: float, sigma: float, steps: int, orders=DEFAULT_ORDERS):
    """Cumulative RDP across `steps` identical rounds for each order."""
    return np.array([_rdp_single(q, sigma, a) * steps for a in orders])


def rdp_to_epsilon(rdp, delta: float, orders=DEFAULT_ORDERS) -> float:
    """Convert an RDP curve to the tightest (epsilon, delta) guarantee."""
    orders = np.asarray(orders, dtype=float)
    rdp = np.asarray(rdp, dtype=float)
    eps = rdp - math.log(delta) / (orders - 1)
    return float(np.min(eps))


class RDPAccountant:
    """Tracks cumulative privacy spend across federated rounds."""

    def __init__(self, sampling_rate: float, noise_multiplier: float,
                 delta: float, orders=DEFAULT_ORDERS):
        self.q = sampling_rate
        self.sigma = noise_multiplier
        self.delta = delta
        self.orders = orders
        self.steps = 0

    def step(self, n: int = 1) -> None:
        self.steps += n

    def epsilon(self) -> float:
        if self.steps == 0 or self.sigma <= 0:
            return 0.0
        rdp = compute_rdp(self.q, self.sigma, self.steps, self.orders)
        return rdp_to_epsilon(rdp, self.delta, self.orders)
