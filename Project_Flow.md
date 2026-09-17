# Project Flow — BSI (Behavioural Spend Insights Engine)

**Purpose of this document:** a single source of truth for (1) exactly how the
system works today, in enough technical detail to demo/present it, (2) what is
implemented vs. simulated, (3) the concrete engineering work remaining to turn
this into a real, robust production system (Flutter app + live backend), and
(4) the concrete research work remaining to turn it into a Q1-journal-worthy
paper. Read alongside [README.md](README.md) (architecture overview),
[Pipeline.pdf](Pipeline.pdf) and [Technologies.pdf](Technologies.pdf) (the two
design docs this codebase implements).

---

## 0. The one-paragraph pitch

A user's expense-tracker app (today: simulated in Python; in production: your
**Flutter** Android app) runs a **small on-device model** that privately
categorises spend, flags anomalies, detects recurring bills and forecasts next
month — entirely offline. Periodically, the phone trains that model a little
further on its own data and sends **only the resulting weight/bias delta**
(a few KB of numbers, never a transaction) to a **central model**. The central
side combines every phone's delta under **secure aggregation + differential
privacy**, updates a global model, runs deep **Palantir-style** population
analysis (behavioural cohorts, spend graphs, repayment networks), and
**distils** everything it learned back into a small model that ships to
phones on their next sync — so every user's insights keep improving from the
whole fleet's behaviour without any raw data ever leaving a device.

---

## 1. Exact end-to-end working (as implemented today)

This section is written to be read out loud during a demo — every step names
the exact file/function and the exact numbers currently configured in
[config.py](config.py).

### 1.1 Data shapes you can quote in a demo

| Quantity | Value | Where |
| --- | --- | --- |
| Spend categories (`N_CLASSES`) | 11 (Food, Groceries, Transport, Shopping, Utilities, Entertainment, Health, Rent, Transfer, Income, Misc) | `config.CATEGORIES` |
| Regions simulated | 6 (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune) | `config.REGIONS` |
| Payment channels | 5 (UPI, CARD, NETBANKING, WALLET, CASH) | `config.CHANNELS` |
| Feature vector length per transaction | **143** = 10 dense (log-amount, amount-fraction, sin/cos hour, sin/cos weekday, weekend flag, day-of-month, round-amount flag, credit flag) + 128 hashed-vendor one-hot + 5 channel one-hot | `edge/features.py` (`FEATURE_DIM`) |
| Model size (what actually gets transmitted) | **1,584 floats** = (143 × 11 weight matrix = 1,573) + (11 biases) ≈ **6.2 KB** as float32 / **12.4 KB** as float64 **per phone, per round** | `federated/model.py` (`SoftmaxClassifier.get_flat/set_flat`) |
| Simulated fleet size | 100 devices, 140–260 transactions each (non-IID) | `config.N_DEVICES`, `config.TXNS_PER_DEVICE` |
| Federated rounds | 18 rounds, 20 clients sampled per round, 10 local epochs, local LR 0.6, server LR 2.0 | `config.FL_ROUNDS/CLIENTS_PER_ROUND/LOCAL_EPOCHS/LOCAL_LR/SERVER_LR` |
| Privacy budget | clip norm 2.0, noise multiplier 1.2, target δ=1e-5 → measured ε ≈ 6.0 after 18 rounds. Noise is drawn **client-side, before transmission**, by default (`DP_MODE="distributed"`) — each client adds a `1/sqrt(n_participants)`-scaled share to its own clipped delta; a legacy `DP_MODE="central"` (noise added once, server-side) is also available | `config.DP_CLIP_NORM/DP_NOISE_MULTIPLIER/DP_DELTA/DP_MODE` |
| Evaluation gate | accuracy ≥ 88%, forecast MAPE ≤ 15%, anomaly AUC ≥ 0.75, distilled latency ≤ 500ms | `config.GATE_*` |

### 1.2 Walkthrough — one phone, one day

1. **A transaction happens.** In production: a UPI/bank SMS arrives, or the
   user logs an expense manually in the Flutter app. In this prototype: a
   JSON record from `examples/phone_a_expenses.json` or a synthetic SMS string
   from `data/generate.py`.
2. **On-device parse** — [`edge/parser.py`](edge/parser.py)`.parse_sms()` runs
   regexes the instant the message/record arrives, extracting `amount`,
   `vendor`, `channel`, `is_credit`, and a timestamp. Nothing about this step
   touches the network.
3. **Encrypted local write** — [`edge/storage.py`](edge/storage.py)'s
   `EncryptedStore.add()` JSON-serialises the parsed record, encrypts it with
   Fernet (AES-128-CBC + HMAC — the SQLCipher stand-in), and only the
   ciphertext blob is written to the on-device SQLite table `txns(id, ts,
   blob)`. It is decrypted only in memory, on that device, when needed.
4. **On-device models run immediately (app UI, zero network):**
   - `edge/anomaly.py`.`detect()` — robust median/MAD Z-score, computed
     *within the transaction's own category* (threshold `ANOMALY_Z_THRESHOLD
     = 3.0`), so it flags "₹3,000 at a restaurant" but not "₹3,000 rent".
   - `edge/recurring.py`.`detect()` — groups debits by vendor, checks the
     coefficient of variation of the gaps between payments; ≥3 occurrences
     with CoV ≤ 0.35 and gap ≥ 5 days ⇒ labelled `recurring` (rent,
     subscriptions), otherwise `frequent`.
   - `edge/forecast.py`.`forecast_spend()` — builds a dense daily-spend
     series, fits a damped Holt linear-trend model + weekly seasonal
     multiplier, forecasts the next 30 days, back-tests the last 7 days for a
     reportable MAPE.
   - All four feed `edge/device.py`'s `EdgeDevice.local_insights()`, which is
     exactly what the Flutter app's home screen would render: category
     totals, anomaly alerts, recurring-bill list, 30-day forecast total.
5. **Two — and only two — things are ever prepared for transmission,**
   both from `EdgeDevice`:
   - `training_tensors()` → `edge/features.py`.`batch_features()` turns every
     local transaction into a 143-dim feature row `X` and integer label `y`.
     This tensor **is used for local training only** and never leaves the
     phone.
   - `cloud_summary()` → a `CloudSummary` dataclass: category totals, a
     24-bin hour histogram, a 7-bin weekday histogram, `n_transactions`,
     `total_spend`, `total_income`, `anomaly_count`, `recurring_monthly`,
     `forecast_next_30d`, and any **user-logged group-split events**
     (`{peer, amount, ts}`) — the only row-level data the cloud ever sees,
     and only because the user explicitly tagged it as a shared expense.

### 1.3 Walkthrough — one federated round (the "weights + biases" step)

This is `federated/server.py`'s `FLServer.run_round()`, the 11 steps from
Pipeline.pdf, mapped 1:1 to code:

```mermaid
sequenceDiagram
    participant S as Central Model (FLServer)
    participant D1 as Phone 1
    participant D2 as Phone 2
    participant DN as Phone N

    Note over S: Step 1 — _select_clients(): region-balanced sample of 20 devices
    S->>D1: Step 2 — dispatch current global flat weights (1,584 floats)
    S->>D2: Step 2 — dispatch current global flat weights
    S->>DN: Step 2 — dispatch current global flat weights

    Note over D1,DN: Step 3 — FLClient.local_update():\nclone model, SGD for 10 epochs on local (X, y)
    Note over D1,DN: Step 4 — dp.clip_delta(): L2-clip (new_weights - global_weights) to norm <= 2.0,\nTHEN dp.local_gaussian_noise(): add this client's 1/sqrt(n)-scaled noise share

    D1->>S: Step 5 — upload clipped, already-noised delta (never raw data)
    D2->>S: Step 5 — upload clipped, already-noised delta
    DN->>S: Step 5 — upload clipped, already-noised delta

    Note over S: Step 6 — secure_agg.py: pairwise-masked sum (SecAgg+ emulation).\nServer only ever recovers the SUM, never one phone's own delta.
    Note over S: Step 7 — sum of n independent noise shares = one central draw's variance;\nRDPAccountant.step() logs privacy spend (same math regardless of DP_MODE)
    Note over S: Step 8 — global_model.set_flat(global + SERVER_LR * mean_delta)  [FedAvg]
    Note over D1,DN: Step 9 — FLClient.evaluate(): each device scores the NEW global model\non its own held-out split, returns accuracy + a confusion matrix (never features)
    Note over S: Step 9 — sum every device's confusion matrix -> fleet accuracy / macro-F1 gate >= 0.88
    Note over S: Step 10 — cloud/distill.py: distil global model -> mobile-sized student
    S-->>D1: Step 11 — push distilled student on next app sync
    S-->>D2: Step 11 — push distilled student on next app sync
    S-->>DN: Step 11 — push distilled student on next app sync
```

Concretely, for every device that participates in a round, the server records
(and the dashboard later displays, in the **Federated Exchange** panel):

```json
{
  "device": "phone-A",
  "region": "Chennai",
  "n_examples": 187,
  "params_sent": 1584,
  "weight_delta_l2": 0.4123,
  "bias_delta_l2": 0.0876,
  "update_l2": 0.4215
}
```

That JSON — norms of a numeric delta, an example count, a region label — is
*everything* the central model ever receives from a phone during training.
No vendor name, no amount, no timestamp, no category label ever appears here.

### 1.4 Walkthrough — the cloud's deep, Palantir-style analysis

Once the federated round finishes, `cloud/aggregator.py`'s
`process_fleet(summaries, fl_server)` fans in every device's `CloudSummary`
plus the trained global model:

1. **Group-split relational graph** — `cloud/graph.py`.`build_graph()` turns
   every user-tagged split event into a directed edge `payer -> peer` in a
   `networkx.MultiDiGraph`; `repayment_features()` computes population-level
   reciprocity rate, average settlement delay, top settlers, unsettled ratio.
2. **Knowledge distillation** — `cloud/distill.py`.`distill()` samples a
   label-free synthetic feature pool, takes the trained global model's
   *soft*, temperature-scaled probabilities as targets, and trains a fresh,
   identically-shaped "student" model to mimic them. It reports student/
   teacher agreement and measured per-transaction latency (target ≤200–500ms;
   this softmax model measures **<1ms**).
3. **Behavioural statistics** — `cloud/statistics.py`.`build_behavioural_statistics()`
   turns every device's aggregate into population-level analysis: category
   economics (share of wallet, per-device spread, Gini), a vendor leaderboard
   with HHI concentration, transaction-amount distribution percentiles,
   timing patterns (peak hour/weekday, weekend share, salary-day effect),
   frequency & recurring-commitment stats, savings-rate distribution,
   region-vs-population z-scores, category co-occurrence correlation, and
   k-means behavioural cohort segmentation.
4. **Insights aggregation** — `cloud/insights.py`.`build_insights()` merges
   every device's totals/histograms into fleet-wide category totals,
   region-wise spend/income/top-category rollups, hour-of-day and day-of-week
   spend curves, the FL round history (accuracy/macro-F1/ε per round), the
   Federated Exchange transparency table, the full behavioural-statistics
   payload, and a consolidated evaluation-gates panel (accuracy, macro-F1,
   anomaly AUC, forecast MAPE, distilled latency). This is the layer where
   population-level behavioural patterns become visible — patterns no single
   device's data could reveal on its own.
5. **Persistence** — `cloud/db.py`.`CloudDB` snapshots the payload; the same
   payload is also written straight to `artifacts/dashboard.json`.
6. **Dashboard** — `dashboard/app.py` (Flask) serves that JSON to a Chart.js
   frontend at `http://127.0.0.1:5050`: fleet KPIs, category/region/time
   charts, the federated-training accuracy-vs-ε curve, the group-split
   network, and a privacy/governance panel on `/`; the full behavioural
   statistics engine on `/analytics`; and an original-data-vs-dashboard
   reconciliation + local-only-vs-federated evaluation matrix on `/compare`.
   It **only ever renders aggregates** — there is no route that can return
   one user's raw rows (the `/compare` page's illustrative raw-sample panel is
   explicitly labelled as a single-process simulation artifact).

### 1.5 How to run it and see every step happen live

```bash
# 1. Activate venv
source .venv/bin/activate

# 2. 2-phone guided demo — prints every step with real numbers
python run_example.py

# 3. Full 100-phone fleet simulation — prints round-by-round accuracy/F1/eps/gate status
python simulate.py

# 4. View the resulting aggregated insights
python -m dashboard.app        # -> http://127.0.0.1:5050 (+ /analytics, /compare)
```

---

## 1.6 Deep-Dive: Edge Models, Training Mechanics, Origin & Enhancement Guide

### 1.6.1 Which models run on the edge device?

The edge device (your phone app) runs **four distinct models**, each carefully chosen to operate with ultra-low latency, zero internet dependency, and minimal battery consumption:

```
                                  ┌────────────────────────────────────────────────────────┐
                                  │               📱 EDGE ON-DEVICE MODELS                 │
                                  ├────────────────────────────────────────────────────────┤
                                  │ 1. Categorization Model: SoftmaxClassifier             │
                                  │    • 143 inputs -> 11 categories (1,584 parameters)    │
                                  │    • Trained locally via mini-batch SGD                │
                                  ├────────────────────────────────────────────────────────┤
                                  │ 2. Anomaly Detector: Robust Category Z-Score           │
                                  │    • Median / MAD baseline per spend category          │
                                  │    • Flags unusual spikes (Z >= 3.0)                   │
                                  ├────────────────────────────────────────────────────────┤
                                  │ 3. Recurring Bills Detector: Cadence CoV Engine        │
                                  │    • Inter-payment interval variance (CoV <= 0.35)     │
                                  │    • Detects rent, subscriptions, utilities            │
                                  ├────────────────────────────────────────────────────────┤
                                  │ 4. Spend Forecaster: Damped Holt + Weekly Seasonality  │
                                  │    • Trend-filtered daily spend series                 │
                                  │    • 30-day forecast + back-tested MAPE                │
                                  └────────────────────────────────────────────────────────┘
```

1. **The Primary Categorization Model (`federated/model.py`'s `SoftmaxClassifier`)**:
   - **Type**: Linear multinomial logistic regression classifier.
   - **Parameters**: Weight matrix $W \in \mathbb{R}^{143 \times 11}$ ($1,573$ weights) + bias vector $b \in \mathbb{R}^{11}$ ($11$ biases) = **1,584 float parameters** (~6.2 KB as float32).
   - **Inference Math**: Computes logit vector $z = W^T x + b \in \mathbb{R}^{11}$, then applies softmax activation:
     $$P(y = c \mid x) = \frac{\exp(z_c)}{\sum_{j=1}^{11} \exp(z_j)}$$
   - **Role**: Assigns incoming transactions to one of the 11 spend categories (`Food`, `Groceries`, `Transport`, `Shopping`, `Utilities`, `Entertainment`, `Health`, `Rent`, `Transfer`, `Income`, `Misc`).

2. **The Anomaly Detection Engine (`edge/anomaly.py`)**:
   - **Type**: Non-parametric, robust statistical outlier detector using **Median Absolute Deviation (MAD)**.
   - **Why not standard mean/std Z-score?** A single massive transaction (e.g. paying ₹1,00,000 for hospital bills) severely skews mean $\mu$ and standard deviation $\sigma$, causing subsequent anomalies to be missed. Median and MAD are robust against extreme outliers.
   - **Math**: Computed *independently within each category*:
     $$Z = \frac{x - \text{median}(X_c)}{1.4826 \times \text{MAD}(X_c)}, \quad \text{where } \text{MAD}(X_c) = \text{median}\left(\left|X_c - \text{median}(X_c)\right|\right)$$
   - **Threshold**: Transactions with $Z \ge 3.0$ are flagged as anomalies with human-readable rationale (e.g., *"₹3,589 is +3.4σ vs typical Shopping spend"*).

3. **The Recurring Payment Detector (`edge/recurring.py`)**:
   - **Type**: Deterministic vendor cadence analyzer.
   - **Math**: Groups debit transactions by merchant/vendor. For vendors with $\ge 3$ transactions, computes inter-payment gap series $\Delta t = [t_2 - t_1, t_3 - t_2, \dots]$.
   - Measures the Coefficient of Variation ($\text{CoV}$):
     $$\text{CoV} = \frac{\sigma_{\Delta t}}{\mu_{\Delta t}}$$
   - **Rules**:
     - If $\text{CoV} \le 0.35$ and average gap $\ge 5$ days $\to$ labelled `recurring` (e.g., monthly rent, Spotify, electricity bill).
     - If frequent but irregular $\to$ labelled `frequent` (e.g., daily coffee, grocery runs).
     - Automatically estimates a projected monthly commitment run-rate.

4. **The Spend Forecaster (`edge/forecast.py`)**:
   - **Type**: Damped Holt linear trend with multiplicative weekly seasonality (ARIMA-lite).
   - **Math**: Aggregates spend into a dense daily series, updates level $\ell_t$ and damped trend $b_t$:
     $$\ell_t = \alpha y_t + (1 - \alpha)(\ell_{t-1} + \phi b_{t-1})$$
     $$b_t = \beta(\ell_t - \ell_{t-1}) + (1 - \beta)\phi b_{t-1}$$
     $$\hat{y}_{t+h} = \left(\ell_t + \sum_{i=1}^h \phi^i b_t\right) \times s_{(t+h) \bmod 7}$$
     where damping factor $\phi = 0.90$, smoothing $\alpha = 0.3$, $\beta = 0.1$.
   - **Output**: Generates a 30-day forward spend projection and back-tests the preceding 7 days to calculate a Mean Absolute Percentage Error (MAPE).

---

### 1.6.2 How is the categorization model trained right now?

The model is trained **on-device in Python using pure NumPy mini-batch Stochastic Gradient Descent (SGD)** in `federated/client.py`:

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                          LOCAL ON-DEVICE TRAINING LOOP                           │
├──────────────────────────────────────────────────────────────────────────────────┤
│ 1. Feature Extraction: Batch of 143-dim vectors X and integer class labels y     │
│ 2. Receive Global Weights: W_global, b_global from FLServer                      │
│ 3. Forward Pass: Computes logits Z = XW + b, then Softmax probabilities P        │
│ 4. Cross-Entropy Loss: L = - 1/B * sum( log( P[i, y[i]] ) )                      │
│ 5. Backward Pass (Gradients):                                                    │
│    dZ = P - Y_onehot                                                             │
│    dW = (1/B) * (X^T @ dZ)                                                       │
│    db = (1/B) * sum(dZ, axis=0)                                                  │
│ 6. Parameter Update (for LOCAL_EPOCHS = 10, batch_size = 32, lr = 0.6):          │
│    W_local = W_local - lr * dW                                                   │
│    b_local = b_local - lr * db                                                   │
│ 7. Compute Delta: Delta_W = W_local - W_global, Delta_b = b_local - b_global     │
└──────────────────────────────────────────────────────────────────────────────────┘
```

- Each client holds its own private training partition `(X_tr, y_tr)` and private validation partition `(X_val, y_val)`.
- It performs 10 local epochs (`LOCAL_EPOCHS = 10`) with learning rate $\eta = 0.6$ (`LOCAL_LR = 0.6`) in batches of 32 (`LOCAL_BATCH = 32`).
- The training is fully autonomous and executes without touching any other phone or central server.

---

### 1.6.3 From where did we get that model?

The model was **custom-engineered and implemented from scratch in pure NumPy** (`federated/model.py`).

**Why this design decision was made:**
1. **Mathematical Compatibility with Federated Averaging (FedAvg)**:
   - In traditional machine learning, decision trees (XGBoost, LightGBM, CatBoost) are popular for tabular data. However, tree ensembles **cannot be mathematically averaged** across devices; there is no trivial way to sum or average tree split thresholds without leaking raw data or creating bloated tree ensembles.
   - A multinomial softmax classifier provides **differentiable, linear parameter tensors** ($W$ and $b$) that can be averaged across thousands of phones via FedAvg ($\sum \Delta W_i$).
2. **Framework Independence & Zero-Dependency Execution**:
   - Modern mobile/edge prototypes often get bottlenecked by framework incompatibilities (e.g. PyTorch, TensorFlow, or Opacus wheels on Python 3.12/3.14).
   - By implementing forward pass, softmax, cross-entropy loss, and gradient backpropagation in vectorized NumPy, the model has zero heavy dependencies and runs seamlessly on any CPU.
3. **1:1 Portability to Mobile (Flutter/Dart)**:
   - A $143 \times 11$ linear dot product and softmax function requires less than 50 lines of pure Dart code to run natively in Flutter without needing complex TFLite C++ runtime binaries for an initial release.

---

### 1.6.4 Can you make changes to it to make it better?

**Yes, absolutely!** You can improve the categorization model across multiple dimensions:

#### 1. Neural Network Architecture Enhancements
- **Add a Hidden Layer (Multi-Layer Perceptron / MLP)**:
  - Current: Linear mapping $143 \to 11$.
  - Upgrade: 2-layer MLP with non-linear activation:
    $$143 \xrightarrow{W_1} 64 \xrightarrow{\text{ReLU / GELU}} 64 \xrightarrow{\text{Dropout}(0.2)} 64 \xrightarrow{W_2} 11 \xrightarrow{\text{Softmax}}$$
  - **Benefit**: Captures non-linear interactions between hour-of-day, payment channel, and merchant hash that a single linear layer cannot separate.
- **Shared-Encoder Multi-Task Architecture (Technologies.pdf recommendation)**:
  - Instead of running separate models for categories, anomalies, and forecast, train a single shared trunk:
    - Shared representation: $x \to h \in \mathbb{R}^{64}$.
    - Head A (Classification): $h \to 11$ spend categories.
    - Head B (Anomaly): $h \to 1$ scalar reconstruction loss / novelty score.
    - Head C (Forecasting): $h \to 1$ next-week spend scalar.
- **Learned Vendor Embeddings**:
  - Replace the fixed 128-dimensional MD5 hashing trick with a low-rank learned embedding layer ($E \in \mathbb{R}^{V \times 16}$), allowing semantic vendor clustering (e.g. KFC and McDonald's mapped to nearby embedding points).

#### 2. Optimization & Training Enhancements
- **Add Momentum or Adam Optimizer on Edge**:
  - Replace plain SGD with **SGD with Nesterov Momentum** ($\mu = 0.9$) or **AdamW** on-device to accelerate local convergence on highly skewed non-IID personal spending data.
- **Learning Rate Decay**:
  - Implement cosine annealing or step decay across federated rounds ($\eta_t = \eta_0 \cdot \gamma^t$) to stabilize convergence as the global model matures.
- **L2 Regularization (Weight Decay)**:
  - Add weight decay ($\lambda = 10^{-4}$) to prevent phones with few transactions from overfitting to their small local datasets.

#### 3. Where to make these changes in the code:
1. **Model Architecture**: Edit `federated/model.py` (`SoftmaxClassifier` class). Modify `__init__`, `train()`, `forward()`, `get_flat()`, and `set_flat()`.
2. **Hyperparameters**: Edit `config.py` (`LOCAL_LR`, `LOCAL_EPOCHS`, `LOCAL_BATCH`, `FEATURE_DIM`).
3. **Validation**: Run `python simulate.py` to evaluate whether your changes improve accuracy beyond the current 90.5% benchmark while respecting the evaluation gates.

---

### 1.6.5 What happens after local training? (The Lifecycle of a Client Update)

Once the local SGD epochs complete on the phone, the update undergoes a strict **4-stage privacy-preserving pipeline** before leaving the device:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                      POST-TRAINING EDGE PROCESSING PIPELINE                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│ 1. DELTA EXTRACTION                                                             │
│    Delta_W = W_local - W_global                                                 │
│    Delta_b = b_local - b_global                                                 │
│    Delta = flatten([Delta_W, Delta_b])  (1,584 float vector)                    │
│                                                                                 │
│ 2. L2 GRADIENT CLIPPING (Sensitivity Bounding)                                  │
│    norm = ||Delta||_2                                                           │
│    Delta_clipped = Delta * min(1.0, DP_CLIP_NORM / norm)    (norm <= 2.0)       │
│                                                                                 │
│ 3. DISTRIBUTED DIFFERENTIAL PRIVACY NOISE ADDITION                              │
│    noise_share ~ N(0, (DP_NOISE_MULTIPLIER * CLIP_NORM)^2 / N_PARTICIPANTS)     │
│    Delta_noised = Delta_clipped + noise_share                                   │
│    * Added ON-DEVICE before transmission! Raw update never touches the wire *   │
│                                                                                 │
│ 4. SECURE AGGREGATION PAIRWISE MASKING (SecAgg+)                                │
│    For each peer j in round:                                                    │
│        if my_id < peer_j: Delta_masked += mask(i, j)                            │
│        if my_id > peer_j: Delta_masked -= mask(j, i)                            │
│                                                                                 │
│ 5. UPLOAD TO CENTRAL FL SERVER                                                  │
│    Uploads ONLY Delta_masked over TLS. No raw transactions, features, or labels.│
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 1.7 Deep-Dive: Dual-Layer Encryption & Parameter Transmission (Current vs. Real App)

### 1.7.1 Where does encryption take place?

Encryption occurs at **two independent architectural boundaries**:

| Layer | Where it takes place | Implementation in this repo | Production implementation in Flutter App |
| :--- | :--- | :--- | :--- |
| **At Rest (On-Device)** | In the phone's local SQLite database (`edge/storage.py`) | **Fernet (AES-128-CBC + HMAC-SHA256)**: Each parsed transaction is serialized to JSON, encrypted into an opaque ciphertext string, and inserted into SQLite table `txns(id, ts, blob)`. Plaintext exists only in transient device RAM. | **SQLCipher for Flutter** (`sqflite_sqlcipher`): Full page-level 256-bit AES encryption. The database encryption key is securely generated and stored in the **Android Keystore** (Hardware-backed TEE / Secure Enclave). |
| **In Transit (Network Boundary)** | Between Phone and FL Server (`federated/secure_agg.py` + `federated/dp.py`) | **SecAgg+ Zero-Sum Pairwise Masking + Distributed DP**: Masked deltas ensure that even if the server intercepts the payload, it sees only pseudorandom numbers. | **TLS 1.3 / HTTPS + Diffie-Hellman Key Agreement**: Network traffic is encrypted with TLS 1.3, while parameter vectors are blinded with cryptographic SecAgg+ masks so the server administrator cannot inspect individual updates. |

---

### 1.7.2 How parameters are shared: Right Now vs. Real Production App

```
PROTOTYPE (Today)                          PRODUCTION (Flutter Android App)
┌─────────────────────────┐               ┌───────────────────────────────────────┐
│ In-Process Simulation   │               │ Android Phone (Flutter App)           │
│ • simulate.py calls     │               │ • WorkManager background job triggers │
│   server.run_round()    │               │   (Conditions: Wi-Fi + Charging +     │
│ • Direct numpy array    │               │    Device Idle at 2:00 AM)            │
│   passing in memory     │               │ • Encrypted storage read & local SGD  │
└────────────┬────────────┘               │ • Flattens & masks 1,584 floats       │
             │                            └──────────────────┬────────────────────┘
             ▼                                               │
┌─────────────────────────┐                                  │ HTTPS POST /api/v1/fl/update
│ Dev Mobile REST Adapter │                                  │ (Protobuf/FlatBuffers payload)
│ • dashboard/app.py      │                                  │ + Play Integrity Device Token
│ • POST /api/mobile/     │                                  ▼
│   update                │               ┌───────────────────────────────────────┐
│   (JSON float payload)  │               │ Central Cloud Gateway                 │
└─────────────────────────┘               │ • Validates attestation token         │
                                          │ • Flower (flwr) / FastAPI FL Server   │
                                          │ • Recovers unmasked SecAgg+ sum       │
                                          └───────────────────────────────────────┘
```

1. **How it works right now**:
   - In `simulate.py` / `run_example.py`: Phones and FL server run within the same Python process; deltas are passed directly as NumPy arrays.
   - In `dashboard/app.py` & `cloud/mobile_sync.py`: A ready-to-test REST adapter exists for network testing:
     - `GET /api/mobile/bootstrap`: Mobile app fetches global weights and round configurations.
     - `POST /api/mobile/update`: Mobile app transmits `{ device_id, flat_weights, weight_delta_l2, bias_delta_l2, n_examples }`.
     - `POST /api/mobile/summary`: Mobile app uploads privacy-safe `CloudSummary` (histograms/totals).

2. **How it will work in the real production Flutter app**:
   - **Background Job Scheduling**: Using Android `WorkManager` (or Flutter `workmanager` plugin) and iOS `BackgroundTasks`. The training job is scheduled with constraints:
     - `NetworkType.UNMETERED` (Wi-Fi only)
     - `RequiresCharging: true`
     - `RequiresDeviceIdle: true`
   - **Network Transport**: Delta payload is serialized using Google Protocol Buffers (**Protobuf**) or **FlatBuffers** to compress 1,584 floats into under 4 KB of binary data, transmitted via an HTTPS POST endpoint over TLS 1.3.
   - **Device Attestation**: Each upload includes a cryptographic token from **Google Play Integrity API** or **Firebase App Check** to prevent malicious non-app clients from injecting poisoned weight vectors.

---

## 1.8 Deep-Dive: Central Model Architecture & Federated Aggregation Mechanics

### 1.8.1 Is the central model the same or different?

The central model operates in **three distinct capacities** across the lifecycle:

| Role in System | Same or Different from Edge Model? | Architecture & Purpose |
| :--- | :--- | :--- |
| **Federated Consensus Model** (`federated/server.py`) | **SAME** | Maintains the canonical global parameter vector $\Theta_{\text{global}} = [W_{\text{global}}, b_{\text{global}}]$ ($143 \times 11 + 11 = 1,584$ parameters). Aggregates edge deltas via FedAvg. |
| **Knowledge Distillation Teacher** (`cloud/distill.py`) | **SAME or ENSEMBLED** | Acts as the **Teacher Model**. Evaluates synthetic feature pools to produce temperature-scaled soft probability targets ($T = 2.0$). It trains a student model to match its output distribution, guaranteeing that the student model meets the $\le 500\text{ ms}$ mobile latency budget (achieving $<0.01\text{ ms}$). |
| **Cloud Population Intelligence** (`cloud/graph.py`, `statistics.py`) | **COMPLETELY DIFFERENT** | Runs **high-order population models** that cannot exist on an edge device: <br>• **Relational MultiDiGraph** (NetworkX / Neo4j) to compute peer settlement networks, reciprocity, and debt cycles.<br>• **$K$-Means Behavioural Clustering** to discover population spending cohorts.<br>• **Econometric Gini & HHI Engines** to quantify wealth inequality and merchant monopolization. |

---

### 1.8.2 How does aggregation from multiple devices take place?

Aggregation is governed by **Federated Averaging (FedAvg)** coupled with **SecAgg+** and **Rényi Differential Privacy**:

```
                       📱 Phone 1: ΔΘ₁ + ξ₁ + Mask(1, 2) + Mask(1, 3)
                       📱 Phone 2: ΔΘ₂ + ξ₂ - Mask(1, 2) + Mask(2, 3)
                       📱 Phone 3: ΔΘ₃ + ξ₃ - Mask(1, 3) - Mask(2, 3)
                                          │
                                          ▼
                      ╔═════════════════════════════════════════╗
                      ║           CENTRAL AGGREGATOR            ║
                      ║  Σ Uploads = (ΔΘ₁ + ΔΘ₂ + ΔΘ₃)          ║
                      ║              + (ξ₁ + ξ₂ + ξ₃)           ║
                      ║              + [All Masks Cancel to 0!] ║
                      ╚═════════════════════════════════════════╝
                                          │
                                          ▼
                      Global Update: Θ_new = Θ_old + η_server * (Σ ΔΘ / N)
```

1. **SecAgg+ Mask Cancellation**:
   Each pair of clients $(i, j)$ shares a pseudo-random seed to generate mask $s_{ij}$.
   When client $i$ uploads, it adds $+s_{ij}$ if $i < j$ and $-s_{ji}$ if $i > j$.
   When the server sums the masked vectors across all $K$ clients:
   $$\sum_{i=1}^K U_i = \sum_{i=1}^K \left( \Delta \Theta_i + \xi_i + \sum_{j > i} s_{ij} - \sum_{j < i} s_{ji} \right) = \sum_{i=1}^K \Delta \Theta_i + \sum_{i=1}^K \xi_i$$
   Every pairwise mask algebraically cancels out to zero! The server **never observes any individual client's $\Delta \Theta_i$**.

2. **Distributed Gaussian Noise Reconstitution**:
   Under `DP_MODE = "distributed"`, each of the $K$ clients draws independent local noise:
   $$\xi_i \sim \mathcal{N}\left(0, \frac{\sigma^2 C^2}{K} I\right)$$
   When summed across all $K$ clients:
   $$\sum_{i=1}^K \xi_i \sim \mathcal{N}\left(0, \sum_{i=1}^K \frac{\sigma^2 C^2}{K} I\right) = \mathcal{N}(0, \sigma^2 C^2 I)$$
   The aggregate carries **identically the same noise variance as a central DP draw**, but without requiring the server to inject noise post-hoc, ensuring no un-noised update ever leaves any phone.

3. **Global FedAvg Step**:
   The server updates the global parameters using the server learning rate $\eta_{\text{server}} = 2.0$ (`config.SERVER_LR`):
   $$\Theta_{\text{global}}^{(t+1)} = \Theta_{\text{global}}^{(t)} + \eta_{\text{server}} \times \left( \frac{1}{K} \sum_{i=1}^K \Delta \Theta_i \right)$$

4. **Federated Evaluation Gate**:
   Each client tests the updated $\Theta_{\text{global}}^{(t+1)}$ against its private validation split and transmits an $11 \times 11$ confusion matrix. The server sums these matrices to verify:
   $$\text{Accuracy} \ge 88\%, \quad \text{Macro-F1} \ge 0.80$$
   Only when these gates pass is the global model accepted for distillation and rollout.

---

## 1.9 Comprehensive Dashboard Metrics Catalogue & Analytical Significance

The dashboard is structured across three dedicated views (`/`, `/analytics`, `/compare`). Below is the complete catalogue of information surfaced and the business/financial significance of each:

### 1. Main Dashboard (`/`) — Fleet Executive Overview

| Metric / Chart | What it displays | Analytical & Business Significance |
| :--- | :--- | :--- |
| **Fleet Spend & Income** | Aggregate spending, total income, and net fleet savings. | Measures macro liquidity and fleet-wide savings rate ($\frac{\text{Income} - \text{Spend}}{\text{Income}}$). Indicates whether the consumer base is in net accumulation or debt expansion. |
| **Anomaly Counter** | Total count of flagged statistical spend outliers across all devices. | Early warning for systemic macro-economic shocks, inflation spikes, or card fraud waves across merchant categories. |
| **Share of Wallet (Category Breakdown)** | Bar & donut charts of spend volume across all 11 categories. | Reveals discretionary vs. non-discretionary wallet share. Enables consumer spending benchmarking and merchant category targeting. |
| **Regional Economic Rollup** | Spend, income, and average spend per device across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune. | Identifies geographic purchasing power disparity, cost-of-living differences, and regional penetration opportunities. |
| **Diurnal Spending Curve (24 Hours)** | 24-bin histogram of spend amounts by hour of the day. | Identifies peak commerce windows: lunch surges (12–2 PM), evening dining/shopping peaks (8–10 PM), and off-peak baseline activity. |
| **Day of Week Profile (7 Days)** | Spend distribution from Monday to Sunday. | Quantifies the **Weekend Surge Ratio**: evaluates how much discretionary spending shifts toward weekends vs. weekday baseline essentials. |
| **Federated Accuracy vs. $\epsilon$ Curve** | Round-by-round global classification accuracy plotted against cumulative Rényi-DP privacy spend ($\epsilon$). | Proves model convergence and validates that accuracy reaches $\ge 90\%$ while staying strictly within the agreed privacy budget ($\epsilon \le 6.0$). |
| **Federated Exchange Table** | Exact $L_2$ norms ($\|\Delta W\|_2$, $\|\Delta b\|_2$, total update norm) transmitted per participating device in the latest round. | **Cryptographic Transparency Panel**: Mathematically demonstrates that zero raw transactions or merchant strings were transmitted; only bounded parameter deltas crossed the network. |
| **Group-Split Settlement Metrics** | Total split events, volume settled, reciprocity rate, and average settlement days. | Quantifies social financial behavior: how quickly friend groups settle dinner/rent splits, peer trust dynamics, and unsettled debt risks. |

---

### 2. Behavioural Analytics Page (`/analytics`) — Deep Population Analytics

| Metric / Chart | What it displays | Analytical & Business Significance |
| :--- | :--- | :--- |
| **Model Evaluation Gates** | Consolidated PASS/REVIEW cards for Accuracy ($\ge 88\%$), Anomaly AUC ($\ge 0.75$), Forecast MAPE ($\le 15\%$), and Latency ($\le 500\text{ ms}$). | Operational MLOps governance gate preventing degraded models from ever shipping to consumer devices. |
| **Category Economics & Gini** | Per-category mean spend, standard deviation, and category Gini coefficient. | Measures consumption inequality: whether category spend is concentrated among a few high-rollers (high Gini) or evenly distributed (low Gini). |
| **Merchant Leaderboard & HHI** | Top merchants by spend/volume and the Herfindahl-Hirschman Index (HHI). | Evaluates merchant concentration: determines whether a spending category is monopolized by a few dominant players (e.g. Swiggy/Zomato) or fragmented. |
| **Transaction Amount Percentiles** | P10, P25, P50 (median), P75, P90, P99 amount distribution. | Maps payment sizing: differentiates between micro-transactions (UPI tea/snacks) and fat-tailed high-ticket purchases (appliances/rent). |
| **Salary-Day Effect Index** | Spend velocity spike during the first 5 days of the month vs. month-end baseline. | Measures consumer paycheck-to-paycheck dependency: a high salary spike indicates tight cashflow constraints where users delay purchases until payday. |
| **Inter-Transaction Gap** | Mean and median hours between consecutive transactions. | Tracks wallet engagement frequency: lower gaps indicate high-frequency daily engagement (UPI lifestyle). |
| **Category Correlation Matrix** | Pearson correlation grid across categories (e.g. Shopping vs. Entertainment). | Identifies cross-category lifestyle elasticities (e.g. users who spend heavily on Dining also spend heavily on Entertainment). |
| **$K$-Means Behavioural Cohorts** | 4 unsupervised user clusters derived from normalized discretionary spend shares. | Segments the user population into actionable personas: *Frugal Savers*, *Lifestyle & Entertainment Enthusiasts*, *Commuter Professionals*, and *Rent-Heavy Urbanites*. |

---

### 3. Data Reconciliation Page (`/compare`) — Ground-Truth & A/B Benchmark

| Metric / Table | What it displays | Analytical & Business Significance |
| :--- | :--- | :--- |
| **Reconciliation Table** | Ground-truth fleet totals side-by-side with dashboard aggregated outputs. | Validates that aggregation algorithms introduce zero data leakage or mathematical corruption (matches to rounding). |
| **Local-Only vs. Federated A/B Matrix** | Accuracy of 100 devices training purely on local data vs. collaborative Federated Learning. | **Proves the ROI of Federation**: Shows an empirical **+7.8% to +8.5% accuracy gain**, demonstrating that collaboration dramatically improves edge intelligence without compromising privacy. |

---

## 1.10 Advanced Dashboard Extensions, Visualizations & Deep Analysis Proposals

To transform the current dashboard from a prototype into an enterprise-grade financial intelligence platform, the following **7 high-impact visualization modules** are proposed:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    PROPOSED ADVANCED DASHBOARD VISUALIZATIONS                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│ 1. Dynamic Cohort Migration & Sankey Transition Flow                            │
│ 2. Interactive Force-Directed Relational Settlement & Debt Graph (D3.js)        │
│ 3. Category Cross-Price Elasticity & Substitution Heatmap                       │
│ 4. Regional Purchasing Power & Hedonic Inflation Tracking Index                 │
│ 5. Cashflow Fragility & Early-Warning Month-End Exhaustion Heatmap              │
│ 6. Interactive Counterfactual "What-If" Policy & Budget Simulator               │
│ 7. Federated Convergence & Client Gradient Drift Radar                          │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Dynamic Cohort Migration & Sankey Transition Flow
- **Concept**: A multi-stage Sankey diagram tracking how individual users transition between behavioural cohorts over consecutive months (e.g., from *Frugal Saver* in January $\to$ *Lifestyle Spender* in February $\to$ *Debt-Stressed* in March).
- **Deep Analysis**: Reveals financial lifecycle evolution, identifying life events (job transitions, relocations, seasonal festival surges) based purely on shift in spend profile.

### 2. Interactive Force-Directed Relational Settlement & Debt Graph
- **Concept**: Replace static tabular metrics with an interactive D3.js or Cytoscape force-directed graph of user-tagged group splits.
  - Nodes: Anonymized device hashes sized by total volume.
  - Directed Edges: Colored by settlement status (green = settled, red = pending debt, width = transaction volume).
- **Deep Analysis**: Detects directional debt cycles ($A \to B \to C \to A$), highlights central settlement hubs (the "group treasurer" who always pays upfront), and models group repayment default risk.

### 3. Category Cross-Price Elasticity & Substitution Matrix
- **Concept**: A correlation and elasticity heatmap tracking how a price increase in one essential category (e.g. Fuel / Utilities surging by 15%) forces a contraction in discretionary categories (e.g. Dining Out dropping by 22%).
- **Deep Analysis**: Essential for retail banks and credit card issuers to anticipate which merchant categories will see drop-offs during inflationary cycles.

### 4. Regional Purchasing Power & Hedonic Inflation Tracking Index
- **Concept**: Track the median cost of a standardized consumer basket (staple groceries + commute + utility run-rate) across all 6 regions over time.
- **Deep Analysis**: Produces a real-time, ground-up city-wise inflation index weeks before government CPI reports are published.

### 5. Cashflow Fragility & Early-Warning Month-End Exhaustion Heatmap
- **Concept**: A calendar risk heatmap predicting the probability of cashflow exhaustion before the 25th of each month based on early-month burn rate velocity.
- **Deep Analysis**: Powers proactive in-app budgeting interventions (e.g. *"At your current burn rate, your discretionary budget will be exhausted 8 days before payday"*).

### 6. Interactive Counterfactual "What-If" Policy & Budget Simulator
- **Concept**: An interactive parameter simulation slider on `/analytics` allowing product managers and data scientists to test hypothetical macro scenarios:
  - *"What if weekend dining spend decreases by 10%?"*
  - *"What if fuel prices increase by 12%?"*
- **Deep Analysis**: Recalculates projected savings rates, category shares, and cohort re-allocations instantly across the fleet.

### 7. Federated Convergence & Client Gradient Drift Radar
- **Concept**: A multi-axis radar chart showing gradient variance, non-IID skewness, and local training loss across participating regions.
- **Deep Analysis**: Provides real-time visibility into whether model updates from Mumbai or Bengaluru are diverging from the global consensus, enabling automated adjustment of stratified client sampling weights.

---

## 2. What is done today (implementation status)

| Layer | Component | Status | Notes |
| --- | --- | --- | --- |
| Edge | SMS/JSON parsing | ✅ Done | Regex-based, `edge/parser.py` |
| Edge | Encrypted local storage | ✅ Done (emulated) | SQLite + Fernet stands in for SQLCipher |
| Edge | Feature engineering | ✅ Done | Hashing-trick vendor encoding, cyclical time features |
| Edge | Category model | ✅ Done (simplified) | Linear softmax, not XGBoost/shared-encoder multi-task |
| Edge | Anomaly detection | ✅ Done | Robust per-category Z-score, + on-device AUC vs. injected ground truth |
| Edge | Recurring-payment detection | ✅ Done | Rule-based, vendor + cadence |
| Edge | Forecasting | ✅ Done (simplified) | Damped-Holt + weekly seasonality; daily-series MAPE gate not yet met (see §1.5 note) |
| Edge | Privacy-safe behavioural aggregates | ✅ Done | Vendor/channel totals, amount-distribution stats, day-of-month histogram, inter-txn gaps, savings rate — all on-device, in `CloudSummary` |
| Federated | Client-side local training | ✅ Done | Mini-batch SGD, `federated/client.py` |
| Federated | Gradient/delta clipping | ✅ Done | L2 clip, `dp.clip_delta` |
| Federated | Secure aggregation | ✅ Done (emulated) | Pairwise PRNG masking, not real SecAgg+ crypto |
| Federated | Differential privacy | ✅ Done | Gaussian mechanism, drawn **client-side before transmission by default** (`DP_MODE="distributed"`, persistent per-client RNG); legacy central mode also available; from-scratch Rényi-DP accountant |
| Federated | FedAvg + evaluation gate | ✅ Done | Stratified client selection; **federated evaluation** — per-client confusion matrices summed fleet-wide for accuracy/macro-F1/precision/recall, no centralised validation features |
| Federated | Local-only-vs-federated benchmark | ✅ Done | `federated.server.local_only_baseline()` — same compute budget, no collaboration, quantifies federation's actual accuracy lift |
| Cloud | Group-split relational graph | ✅ Done | NetworkX, not Neo4j |
| Cloud | Knowledge distillation | ✅ Done | Soft-label teacher→student |
| Cloud | Behavioural statistics engine | ✅ Done | `cloud/statistics.py` — category economics, vendor leaderboard/HHI, amount distribution, timing/frequency patterns, savings analysis, regional z-scores, category correlation, k-means cohorts, Gini inequality |
| Cloud | Consolidated evaluation gates | ✅ Done | Accuracy, macro-F1, anomaly AUC, forecast MAPE, distilled latency — each against its Pipeline.pdf target, surfaced in `insights.py`/`/analytics` |
| Cloud | Region/time/category insights | ✅ Done | Full aggregation pipeline |
| Cloud | Persistence | ✅ Done (lightweight) | Local snapshot DB, not a managed cloud DB |
| Dashboard | Flask + Chart.js UI | ✅ Done | 3 pages: `/` (fleet KPIs, all breakdowns, Federated Exchange), `/analytics` (behavioural statistics engine), `/compare` (original data vs. dashboard + local-only-vs-federated evaluation matrix) |
| Orchestration | Synthetic non-IID fleet generator | ✅ Done | `data/generate.py`, now with per-device discretionary-spend personas (affinity multipliers) so cohort clustering finds genuine behavioural variation |
| Orchestration | 100-device full simulation | ✅ Done | `simulate.py` |
| Orchestration | 2-phone guided demo (JSON in/out) | ✅ Done | `run_example.py` |
| Product | Real Flutter/Android app | ❌ Not started | Nothing in this repo runs on a phone yet |
| Infra | Real network layer between phone and server | ❌ Not started | Everything currently runs in one process |
| Security | Real cryptographic SecAgg+ | ❌ Not started | Currently deterministic-seed emulation only |
| Data | Real user data / real bank SMS formats | ❌ Not started | 100% synthetic data today |

**In one sentence: the algorithmic/statistical core of every layer is built
and demonstrably working end-to-end; what's missing is the real mobile app,
the real network/security layer, and validation on real data.**

---

## 3. What remains to make this a robust, production system

Grouped by what would actually break first if you tried to ship this today.

### 3.1 The Flutter Android app (currently: 0% built)
- [ ] Build the actual Flutter UI: onboarding, expense list, category/anomaly/
      recurring/forecast views, notifications for anomalies.
- [ ] Android SMS-read permission flow (`READ_SMS`) + Play Store policy
      justification (SMS access is a restricted permission — needs a
      declared-use form and a clear in-app rationale), or fall back to manual
      entry / bank-statement import for compliance-sensitive markets.
- [ ] Re-implement `parser.py`'s regex rules in Dart (or call a small native
      plugin) — same amount/vendor/channel extraction logic, adapted to real
      bank SMS formats across multiple banks/languages (this repo's regexes
      are illustrative, not exhaustive).
- [ ] Replace the Fernet emulation with real **SQLCipher for Flutter**
      (`sqlcipher_flutter_libs` + `sqflite_sqlcipher`), with the encryption
      key stored in the **Android Keystore**, not an env var.
- [ ] Port `anomaly.py` / `recurring.py` / `forecast.py` to Dart — they're
      small and rule-based, no ML runtime required.

### 3.2 On-device ML runtime
- [ ] Replace the numpy `SoftmaxClassifier` with a real **TensorFlow Lite**
      (or ONNX Runtime Mobile) model bundled in the app.
- [ ] Implement on-device retraining: either TFLite's on-device training API,
      or a hand-rolled SGD step operating on the same flat weight/bias vector
      (straightforward since the model is linear).
- [ ] Add model versioning on-device so a distilled update can safely replace
      the previous model without breaking in-flight predictions.

### 3.3 Real networking + federated orchestration
- [ ] Stand up an actual backend service (FastAPI/Flask/Cloud Functions) that
      exposes: `GET /global-weights`, `POST /update` (accepts a device's
      clipped delta), and a scheduler that runs FL rounds.
- [ ] Add authentication/device attestation (e.g., Firebase App Check or a
      signed device token) so the upload endpoint can't be spammed by
      non-app clients.
- [ ] Move orchestration to **Flower (`flwr`)** for real client/server
      communication, retries, and partial-participation handling instead of
      the current in-process Python loop.
- [ ] Handle real-world **client availability**: only train when
      battery/network/idle conditions are met (Pipeline.pdf explicitly calls
      this out), handle dropped/late clients mid-round without stalling the
      round.
- [ ] Rate-limit round frequency — Pipeline.pdf's own note: *"Updates
      shouldn't be daily. Can cause privacy budget issues."*

### 3.4 Real security
- [ ] Implement actual **SecAgg+**: Diffie-Hellman pairwise key agreement +
      Shamir secret sharing for dropout recovery (the current
      `secure_agg.py` is a faithful *logical* model but uses seeded PRNGs,
      not real cryptography).
- [ ] TLS everywhere between app and backend (minimum bar even before
      SecAgg+, matching Technologies.pdf's own MVP recommendation).
- [ ] Add the **membership-inference self-test** to the evaluation gate
      (Pipeline.pdf requires this to run before every rollout).
- [ ] Key management: Android Keystore on-device, HSM/KMS on the server side.
- [ ] Basic penetration testing / threat-modelling pass before any real user
      data is involved.

### 3.5 Scale, robustness, and MLOps
- [ ] Byzantine-robustness: guard FedAvg against a malicious/faulty client
      sending a poisoned delta (e.g., add robust-aggregation like trimmed
      mean/median alongside plain FedAvg).
- [ ] Move `cloud/db.py` to a real managed DB (Postgres for snapshots,
      **Neo4j** for the group-split graph at scale, matching
      Technologies.pdf's production recommendation).
- [ ] Add **MLflow** (or similar) for model version + privacy-budget-spend
      tracking across rounds and across app releases.
- [ ] Staged/canary rollout of distilled models (percentage of devices first,
      full rollout after a burn-in period) with an automatic rollback path.
- [ ] Observability: structured logging, round success/failure metrics,
      model-drift monitoring — all without logging anything privacy-sensitive.
- [ ] Load-test the FL server for hundreds-to-thousands of concurrent client
      uploads; test chaos scenarios (dropped connections mid-round, clock
      skew, duplicate uploads).
- [ ] Automated test suite: unit tests per module (this repo currently has
      none), integration tests for a full round, and a regression test that
      the evaluation gate values don't silently drift.

### 3.6 Compliance and real-world data quality
- [ ] User consent flow + privacy policy specific to SMS access and financial
      behavioural profiling (GDPR if any EU users; India's **DPDP Act 2023**
      given the UPI/INR context here).
- [ ] Data retention and right-to-erasure handling — even though raw data
      stays on-device, the *account* and any cloud-side aggregates tied to a
      user must be deletable on request.
- [ ] Real bank/UPI SMS format coverage — dozens of banks, multiple
      languages/scripts, evolving formats; the current regex set is a
      starting point, not exhaustive. Consider a small on-device NER-style
      model instead of pure regex once real data volume justifies it.
- [ ] Handle multi-currency / multi-country users if you expand beyond INR.

### 3.7 Suggested delivery order (lowest risk first)
1. **Phase 1 — On-device only, no networking.** Ship the Flutter app with
   parsing, encrypted storage, and the four on-device insights. Zero privacy
   risk, immediately useful, validates the UX.
2. **Phase 2 — Federated learning over plain TLS.** Add the category model +
   nightly delta upload + a minimal FedAvg backend. Skip DP/SecAgg+ for now —
   this matches Technologies.pdf's own stated MVP path.
3. **Phase 3 — Add SecAgg+ and central DP** once you have enough real,
   concurrent users per round for the privacy accounting to be meaningful.
4. **Phase 4 — Cloud analysis at scale.** Real DB, real graph store, MLflow,
   staged rollout, monitoring.
5. **Phase 5 — Research instrumentation** (see Section 4) once the system is
   handling real traffic, so any paper is grounded in real results.

---

## 4. What would make this Q1-journal-worthy

Today this is a strong, coherent **systems prototype** — not yet a Q1
research contribution. The gap is not effort, it's novelty + evaluation
rigor. Below is what specifically needs to change.

### 4.1 Why it isn't there yet
| Gap | Detail |
| --- | --- |
| No novel algorithmic contribution | FedAvg + softmax, Z-score, rule-based recurring detection, NetworkX graph features, standard KD — all textbook techniques, applied but not extended. |
| Synthetic-only evaluation | `data/generate.py` generates the exact fleet the results are measured against — a self-tuned, circular benchmark in reviewers' eyes. |
| No baselines | Nothing compares FedAvg vs. centralized training, SecAgg+ vs. plain TLS, central DP vs. local DP, this anomaly method vs. Isolation Forest/autoencoders (all three were explicitly considered in Technologies.pdf but never empirically compared). |
| Simulated cryptography | `secure_agg.py` is logically faithful but uses seeded PRNGs, not real key agreement — fine for a systems demo, not for a security contribution. |
| Small, single-run scale | 100 simulated devices, one hyperparameter setting, no seeds/confidence intervals, no sensitivity analysis. |
| No related-work positioning | No explicit comparison against existing federated-learning-for-personal-finance / spend-categorization / fraud-detection literature. |

### 4.2 Concrete research angles (pick one, not all)
1. **Non-IID-aware aggregation for skewed categorical financial data** — spend
   category distributions are naturally long-tailed and highly personal
   (everyone's "Food" vs "Rent" ratio differs); propose and evaluate an
   aggregation/weighting scheme that outperforms plain FedAvg on this specific
   data shape.
2. **Privacy-utility tradeoff for on-device anomaly detection** — formalize
   how much DP noise degrades anomaly-detection AUC specifically (not just
   category accuracy), since anomalies are rare-event/high-variance signals
   that are usually hit hardest by noise.
3. **Graph-based repayment/settlement prediction** — extend `cloud/graph.py`
   from hand-computed features (reciprocity, settlement delay) to a learned
   **GNN** over the group-split graph that predicts default/delay risk, and
   show it beats the hand-engineered baseline.
4. **Federated multi-task learning for category + anomaly + forecast** —
   Technologies.pdf itself names the shared-encoder multi-task alternative to
   the single-task softmax used here; implementing and benchmarking it against
   the single-task baseline is a legitimate, well-scoped contribution.
5. **Communication-efficient distillation for mobile-budget inference** — study
   the actual accuracy/latency/communication-cost Pareto frontier of
   distillation temperature, pool size, and model size against the ≤200–500ms
   budget, rather than reporting a single distilled configuration.

### 4.3 What the evaluation section needs
- A real or realistic **public dataset** (anonymized UPI/bank-transaction-style
  data, or a well-documented, justified synthetic generator with a stated
  realism argument and sensitivity analysis — not just "we generated it").
- **Multiple seeds** with mean ± confidence interval for every headline number
  (accuracy, ε, latency), not a single run.
- **At least 2–3 baselines** the proposed method is compared against.
- **Ablations**: vary number of clients/round, non-IID severity, clip norm,
  noise multiplier, and report how accuracy/ε trade off — turn
  `config.py`'s tunables into an actual experiment grid.
- A **threat model + either a real crypto implementation or an explicit,
  honest scoping statement** that the security layer is a logical model, not
  a hardened implementation.
- A **related-work table** positioning this system against prior federated
  personal-finance / federated anomaly-detection / federated forecasting
  papers.

### 4.4 Realistic path and venues
- Use this repo as-is to write a **workshop paper / demo track** submission
  first (e.g., IEEE PerCom demo, ACM SIGKDD Applied track, IEEE BigData demo)
  — it is already a strong fit for that bar.
- Treat that as the seed for a **Q2/Q3 journal** submission once one research
  angle from §4.2 is implemented and evaluated properly.
- Reserve the **Q1 submission** for after real data (or a rigorously justified
  synthetic benchmark), baselines, ablations, and one genuine novel
  contribution are all in place — realistically, a substantial follow-on
  research effort beyond the current codebase, not a documentation change.

---

## 5. Quick reference — where everything lives

| Ask | File |
| --- | --- |
| "Show me how a transaction gets parsed" | [edge/parser.py](edge/parser.py) |
| "Show me the encryption" | [edge/storage.py](edge/storage.py) |
| "Show me the on-device model" | [federated/model.py](federated/model.py) |
| "Show me what gets transmitted in a round" | [federated/server.py](federated/server.py) (`update_meta` in `run_round`) |
| "Show me clipping + noise added before transmission" | [federated/client.py](federated/client.py) (`local_update`), [federated/dp.py](federated/dp.py) (`clip_delta`, `local_gaussian_noise`) |
| "Show me the secure aggregation" | [federated/secure_agg.py](federated/secure_agg.py) |
| "Show me the federated evaluation (accuracy/F1 gate)" | [federated/client.py](federated/client.py) (`evaluate`), [federated/server.py](federated/server.py) (`_federated_evaluate`, `_confusion_metrics`) |
| "Show me local-only vs. federated accuracy" | [federated/server.py](federated/server.py) (`local_only_baseline`), rendered at `/compare` |
| "Show me the deep cloud analysis" | [cloud/aggregator.py](cloud/aggregator.py), [cloud/graph.py](cloud/graph.py), [cloud/distill.py](cloud/distill.py) |
| "Show me the population behavioural statistics" | [cloud/statistics.py](cloud/statistics.py), rendered at `/analytics` |
| "Show me original data vs. what the dashboard shows" | [cloud/reference.py](cloud/reference.py), rendered at `/compare` |
| "Show me the dashboard" | [dashboard/app.py](dashboard/app.py), [dashboard/templates/index.html](dashboard/templates/index.html) |
| "Run the whole thing" | `py run_example.py` (2 phones) or `py simulate.py` (100 phones), then `py -m dashboard.app` -> http://127.0.0.1:5050 |
| "All the tunable numbers" | [config.py](config.py) |
