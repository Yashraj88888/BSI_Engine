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
_REPO_ARTIFACT_DIR = os.path.join(ROOT_DIR, "artifacts")
# On Render, set BSI_ARTIFACT_DIR=/var/data/artifacts (persistent disk mount).
ARTIFACT_DIR = os.environ.get("BSI_ARTIFACT_DIR", _REPO_ARTIFACT_DIR)
CLOUD_DB_PATH = os.path.join(ARTIFACT_DIR, "cloud.db")
COMPARISON_DATA_PATH = os.path.join(ARTIFACT_DIR, "comparison.json")
DASHBOARD_DATA_PATH = os.path.join(ARTIFACT_DIR, "dashboard.json")
MOBILE_STATE_PATH = os.path.join(ARTIFACT_DIR, "mobile_state.json")
MOBILE_SUMMARIES_PATH = os.path.join(ARTIFACT_DIR, "mobile_summaries.json")

os.makedirs(ARTIFACT_DIR, exist_ok=True)

# LIVE_ONLY (default on): the dashboard/model state come exclusively from real
# phones. No simulated data is seeded or served. Set BSI_LIVE_ONLY=0 to get the
# old simulation behaviour (py simulate.py) for local demos.
LIVE_ONLY = os.environ.get("BSI_LIVE_ONLY", "1") != "0"

# First boot on an empty persistent disk (simulation mode only): seed artifacts.
if (not LIVE_ONLY and ARTIFACT_DIR != _REPO_ARTIFACT_DIR
        and os.path.isdir(_REPO_ARTIFACT_DIR)):
    import shutil
    for _name in os.listdir(_REPO_ARTIFACT_DIR):
        _src = os.path.join(_REPO_ARTIFACT_DIR, _name)
        _dst = os.path.join(ARTIFACT_DIR, _name)
        if os.path.isfile(_src) and not os.path.exists(_dst):
            shutil.copy2(_src, _dst)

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

# Model / contract versioning.
MODEL_VERSION = "v1.0.0"

# --------------------------------------------------------------------------- #
# Contract / model versioning (locked interfaces, see contracts/)
# --------------------------------------------------------------------------- #
MODEL_VERSION = "v1.0.0"         # human-readable model tag (manual bump)

# --------------------------------------------------------------------------- #
# Federated learning round (Pipeline.pdf, 11-step round)
# --------------------------------------------------------------------------- #
FL_ROUNDS = 18                 # global training rounds
CLIENTS_PER_ROUND = 20         # sampled participants per round (step 1)
LOCAL_EPOCHS = 12              # on-device epochs (step 3)
LOCAL_LR = 0.65                # local SGD learning rate
LOCAL_BATCH = 32
SERVER_LR = 2.2                # server-side FedAvg step size (FedOpt-style)
SERVER_LR_DECAY = 0.95         # server learning rate decay factor per round

# Differential privacy — central DP with an RDP accountant (Technologies.pdf:
# "Renyi DP on central seems to be good, in order to avoid heavy data
# degradation").
DP_CLIP_NORM = 2.0             # L2 clip on each client delta (step 4)
DP_NOISE_MULTIPLIER = 1.2      # sigma relative to clip norm (step 7)
DP_DELTA = 1e-5               # target delta for (eps, delta)
DP_EPSILON_BUDGET = 6.0        # cumulative-epsilon budget cap (budget_exhausted)
DP_MODE = "distributed"

# Secure aggregation (SecAgg+ pairwise masking, step 6).
SECURE_AGG_ENABLED = True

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

# Behavioural statistics / synthetic data knobs referenced throughout the
# pipeline.
VENDOR_TOP_N = 12
COHORT_K = 4
INJECTED_ANOMALY_TAIL = (4, 7)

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
# Dashboard server
# --------------------------------------------------------------------------- #
#DASHBOARD_HOST = os.environ.get("BSI_DASHBOARD_HOST", "127.0.0.1")
#DASHBOARD_PORT = int(os.environ.get("BSI_DASHBOARD_PORT", "5050"))
# Dashboard server
DASHBOARD_HOST = os.environ.get("BSI_DASHBOARD_HOST", os.environ.get("HOST", "0.0.0.0"))
DASHBOARD_PORT = int(os.environ.get("BSI_DASHBOARD_PORT", os.environ.get("PORT", "5050")))


# Mobile dev adapter.
MOBILE_AUTO_ADVANCE_MIN_UPDATES = 2
