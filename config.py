"""Central configuration for the BSI federated pipeline.

Everything tunable in one place so the edge, federated and cloud layers stay
consistent. Values mirror the targets stated in Pipeline.pdf (accuracy >= 88%,
forecast MAE within 10-15%, distilled latency <= 200-500ms) and the technology
choices in Technologies.pdf.
"""
from __future__ import annotations

import os

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT_DIR, "data")
ARTIFACT_DIR = os.path.join(ROOT_DIR, "artifacts")
CLOUD_DB_PATH = os.path.join(ARTIFACT_DIR, "cloud.db")
DASHBOARD_DATA_PATH = os.path.join(ARTIFACT_DIR, "dashboard.json")
COMPARISON_DATA_PATH = os.path.join(ARTIFACT_DIR, "comparison.json")
MOBILE_STATE_PATH = os.path.join(ARTIFACT_DIR, "mobile_state.json")
MOBILE_SUMMARIES_PATH = os.path.join(ARTIFACT_DIR, "mobile_summaries.json")

# 5000 collides with macOS's AirPlay Receiver (ControlCenter); default to a
# port that doesn't need that service disabled. Override with BSI_DASHBOARD_PORT.
DASHBOARD_PORT = int(os.environ.get("BSI_DASHBOARD_PORT", 5050))
DASHBOARD_HOST = os.environ.get("BSI_DASHBOARD_HOST", "127.0.0.1")

os.makedirs(ARTIFACT_DIR, exist_ok=True)

# --------------------------------------------------------------------------- #
# Domain taxonomy
# --------------------------------------------------------------------------- #
CATEGORIES = [
    "Food",
    "Groceries",
    "Transport",
    "Shopping",
    "Utilities",
    "Entertainment",
    "Health",
    "Rent",
    "Transfer",
    "Income",
    "Misc",
]
CATEGORY_INDEX = {c: i for i, c in enumerate(CATEGORIES)}
N_CLASSES = len(CATEGORIES)

REGIONS = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]

CHANNELS = ["UPI", "CARD", "NETBANKING", "WALLET", "CASH"]

# Number of hashed vendor buckets (feature hashing trick, replaces XGBoost's
# manual per-merchant features). Sized well above the merchant cardinality so
# collisions stay rare and each merchant is near-linearly separable.
VENDOR_HASH_DIM = 128

# --------------------------------------------------------------------------- #
# Federated learning round (Pipeline.pdf, 11-step round)
# --------------------------------------------------------------------------- #
FL_ROUNDS = 18                 # global training rounds
CLIENTS_PER_ROUND = 20         # sampled participants per round (step 1)
LOCAL_EPOCHS = 10              # on-device epochs (step 3)
LOCAL_LR = 0.6                 # local SGD learning rate
LOCAL_BATCH = 32
SERVER_LR = 2.0                # server-side FedAvg step size (FedOpt-style)

# Differential privacy — an RDP accountant tracks the cumulative (eps, delta)
# budget (Technologies.pdf: "Renyi DP ... seems to be good, in order to avoid
# heavy data degradation") regardless of *where* the Gaussian noise is drawn.
DP_CLIP_NORM = 2.0             # L2 clip on each client delta (step 4)
DP_NOISE_MULTIPLIER = 1.2      # sigma relative to clip norm (step 7)
DP_DELTA = 1e-5               # target delta for (eps, delta)

# DP_MODE governs *where* the Gaussian noise is generated:
#   "distributed" (default, industry pattern) - each client adds its own share
#     of the noise, scaled by 1/sqrt(n_participants), to its clipped delta
#     BEFORE it ever leaves the device. Once SecAgg+ sums n iid client noise
#     draws the aggregate variance matches (noise_multiplier * clip_norm)^2
#     exactly - identical privacy guarantee, but no unmasked update, clipped or
#     otherwise, is ever transmitted without its own local noise already on it.
#   "central" (legacy) - clients only clip; the server adds all the noise to
#     the securely-aggregated sum. Kept for comparison/ablation.
DP_MODE = "distributed"

# Secure aggregation (SecAgg+ pairwise masking, step 6).
SECURE_AGG_ENABLED = True

# Mobile dev-adapter settings. The adapter accepts real phone uploads and can
# advance a lightweight development round once enough updates are queued.
MOBILE_AUTO_ADVANCE_MIN_UPDATES = 2

# Evaluation gate thresholds (Pipeline.pdf "Evaluation Parameters").
GATE_MIN_ACCURACY = 0.88
GATE_MAX_FORECAST_MAPE = 0.15
GATE_MIN_ANOMALY_AUC = 0.75
GATE_MAX_LATENCY_MS = 500

# --------------------------------------------------------------------------- #
# On-device models
# --------------------------------------------------------------------------- #
ANOMALY_Z_THRESHOLD = 3.0      # Z-score cutoff (Technologies.pdf choice)
RECURRING_MIN_OCCURRENCES = 3  # min repeats to call a payment recurring
RECURRING_INTERVAL_TOL = 0.35  # allowed CoV of inter-payment gaps

# --------------------------------------------------------------------------- #
# Simulation
# --------------------------------------------------------------------------- #
N_DEVICES = 100                # simulated Android phones
TXNS_PER_DEVICE = (140, 260)   # min/max synthetic transactions per device
RANDOM_SEED = 42

# On-device encryption key (SQLCipher emulation). In production this lives in
# the Android Keystore, never in source.
LOCAL_STORAGE_KEY_ENV = "BSI_LOCAL_KEY"

# --------------------------------------------------------------------------- #
# Behavioural statistics engine (cloud/statistics.py)
# --------------------------------------------------------------------------- #
VENDOR_TOP_N = 12                # top vendors kept per device summary (bounds payload size)
COHORT_K = 4                     # number of behavioural cohorts (k-means)
INJECTED_ANOMALY_TAIL = (4, 7)   # sigma-multiple range for synthetic ground-truth anomalies
