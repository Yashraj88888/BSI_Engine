# BSI — Behavioural Spend Insights Engine (Federated Learning)

A privacy-preserving, federated **Behavioural Insights & Analysis Engine**,
built to mirror a real product shape:

> An expense-tracker app on a user's phone (in production: your **Flutter**
> Android app) runs a **lightweight on-device model** that categorises spend,
> flags anomalies, detects recurring bills and forecasts the next month —
> instantly, offline, in the app UI. It never uploads a single transaction.
> Instead it periodically transmits only its **model weight/bias deltas** to a
> **central model** — running locally or in the cloud — which is powerful
> enough to combine every user's contribution into deep, **Palantir-style**
> population-level behavioural analysis (spend graphs, cohort patterns,
> repayment networks, trend forecasting) and then **distils** what it learned
> back down into a smarter on-device model for next time.

This repository is a fully working, inspectable **Python prototype of that
exact architecture** — everything except the phone's UI (which would be your
Flutter app). It implements two design documents end-to-end:
[Pipeline.pdf](Pipeline.pdf) (the 6-stage data-flow pipeline + the 11-step
federated training round + the evaluation gate) and
[Technologies.pdf](Technologies.pdf) (the per-layer technology choices and
why they were picked). See [From this prototype to your Flutter app](#from-this-prototype-to-your-flutter-app)
for how to carry this straight into your real Android app.

---

## Architecture

```mermaid
flowchart TB
    subgraph EDGE["📱 EDGE — one instance per Android phone"]
        direction TB
        SMS["Bank / UPI SMS\nor JSON expense log"] --> PARSER["parser.py\nregex extraction:\namount · vendor · channel · credit?"]
        PARSER --> STORE["storage.py\nEncryptedStore\n(SQLite + Fernet/AES,\nSQLCipher stand-in)"]
        STORE --> FEATS["features.py\nvectorise: log-amount, time-of-day,\nhashed-vendor, channel one-hot"]
        FEATS --> CAT["category model\n(softmax classifier)"]
        STORE --> ANOM["anomaly.py\nrobust Z-score per category"]
        STORE --> REC["recurring.py\nvendor-cadence rules"]
        STORE --> FC["forecast.py\ndamped-trend + weekly ARIMA-lite"]
        CAT --> UI["📲 in-app insights\n(labels / alerts / forecast)"]
        ANOM --> UI
        REC --> UI
        FC --> UI
    end

    FEATS -. "local training tensors\n(never leave the phone)" .-> CLIENT
    STORE -. "privacy-safe summary\n(totals, histograms, no rows)" .-> CLOUD

    subgraph FED["🔒 FEDERATED — central model"]
        direction TB
        CLIENT["client.py\nlocal SGD on-device, clip Δ (L2 ≤ clip norm),\nADD this client's noise share HERE\n(DP_MODE=distributed, before transmission)"] --> SEL["server.py\nstratified client selection"]
        SEL --> DISPATCH["dispatch current global\nweights + biases"]
        DISPATCH --> CLIENT
        CLIENT --> MASK["secure_agg.py\nSecAgg+ pairwise masking\n(server never sees one update)"]
        MASK --> DP["dp.py\nsum of already-noised deltas =\nRényi-DP accountant tracks (ε, δ)"]
        DP --> FEDAVG["FedAvg global update\n+ federated evaluation gate\n(per-client confusion matrices\nsummed → accuracy/F1 ≥ target)"]
    end

    subgraph CLOUD["☁️ CLOUD — deep, Palantir-style analysis"]
        direction TB
        GRAPH["graph.py\ngroup-split relational graph\n(NetworkX) → repayment features"]
        DISTILL["distill.py\nteacher (global model) →\nstudent (mobile-sized) via KD"]
        STATS["statistics.py\nbehavioural stats: category/vendor/\ntiming/frequency/savings, cohorts,\ncorrelation, Gini, regional z-scores"]
        INSIGHTS["insights.py\nregion / time / category /\nfleet KPI + evaluation-gate aggregation"]
        DB["db.py\ncloud DB snapshot"]
        GRAPH --> INSIGHTS
        DISTILL --> INSIGHTS
        STATS --> INSIGHTS
        INSIGHTS --> DB
    end

    FEDAVG --> DISTILL
    FEDAVG --> INSIGHTS
    DISTILL -. "distilled student model\npushed on next app sync" .-> CAT
    DB --> DASH["Flask + Chart.js dashboard\n(dashboard/app.py)\n/ · /compare · /analytics\naggregated, privacy-safe only"]
```

### Mapping to the design docs

| Pipeline.pdf stage | Where it lives |
| --- | --- |
| On-device parse (nothing leaves device) | [edge/parser.py](edge/parser.py), [edge/storage.py](edge/storage.py) |
| On-device models (category/anomaly/forecast/recurring) | [edge/features.py](edge/features.py), [edge/anomaly.py](edge/anomaly.py), [edge/forecast.py](edge/forecast.py), [edge/recurring.py](edge/recurring.py) |
| 11-step federated round (select→dispatch→train→clip→secure upload→SecAgg+→central DP→global update→eval gate) | [federated/server.py](federated/server.py), [federated/client.py](federated/client.py), [federated/secure_agg.py](federated/secure_agg.py), [federated/dp.py](federated/dp.py) |
| Distillation (10) + rollout (11) | [cloud/distill.py](cloud/distill.py) |
| Group-split → relational graph → repayment features | [cloud/graph.py](cloud/graph.py) |
| Aggregated, privacy-safe business dashboard | [dashboard/app.py](dashboard/app.py), [dashboard/templates/index.html](dashboard/templates/index.html) |

| Technologies.pdf choice | Implementation note |
| --- | --- |
| XGBoost / shared model — category | Federated **multinomial softmax** (weights+biases → FedAvg-able, distillable) — [federated/model.py](federated/model.py) |
| **Z-score** — anomaly | Robust median/MAD Z-score — [edge/anomaly.py](edge/anomaly.py) |
| **ARIMA** — forecast | Damped-trend + weekly-seasonal ARIMA-family forecaster (swap in `statsmodels`) — [edge/forecast.py](edge/forecast.py) |
| **SQLCipher** — storage | SQLite + Fernet (AES) transparent field encryption — [edge/storage.py](edge/storage.py) |
| **Flower (flwr)** — orchestration | Framework-faithful client/server round emulated in numpy — [federated/](federated/) |
| **SecAgg+** — secure aggregation | Pairwise seeded masking that cancels on sum — [federated/secure_agg.py](federated/secure_agg.py) |
| **Rényi DP** — privacy | Clip + Gaussian + RDP (moments) accountant → (ε, δ). Noise is drawn **client-side, before transmission**, by default (`DP_MODE="distributed"`): each client adds its own share, scaled by `1/sqrt(n_participants)`, so the securely-aggregated sum carries exactly the same total noise variance a single central draw would — [federated/dp.py](federated/dp.py) |
| **Neo4j + NetworkX** — group-split | NetworkX relational graph + repayment/settlement features — [cloud/graph.py](cloud/graph.py) |
| **Teacher-student distillation** | Soft-label KD to a mobile student under latency budget — [cloud/distill.py](cloud/distill.py) |
| **Population behavioural statistics** | Category/vendor/timing/frequency/savings analysis, Gini inequality, regional z-scores, category correlation, k-means cohort segmentation — [cloud/statistics.py](cloud/statistics.py) |

> **Why numpy instead of the exact libraries?** The target machine runs Python
> 3.14, which currently has no wheels for `xgboost`, `flwr`, `statsmodels`,
> `opacus` or `torch`. Each is re-implemented faithfully in numpy/sklearn so the
> whole pipeline is runnable today; [requirements.txt](requirements.txt) lists
> the drop-in production equivalents.

---

## How data flows, end to end

This is Pipeline.pdf's 6 stages, narrated against the actual code that runs
them. Nothing described as "stays on device" ever crosses a network call in
this codebase — [edge/device.py](edge/device.py) only ever returns two kinds
of payload out of an `EdgeDevice`: a flat numpy **weight/bias delta** (to the
FL server) and a `CloudSummary` dataclass of **pre-aggregated totals /
histograms** (to the cloud) — never a raw transaction row.

**Stage 1 — On-device ingestion (nothing leaves the phone).**
A raw bank/UPI SMS (or, in the worked example, a JSON expense record) hits
[parser.py](edge/parser.py). Regex heuristics pull out amount, vendor, channel
and credit/debit — the moment the message arrives. The parsed record is handed
to [storage.py](edge/storage.py)'s `EncryptedStore`, which serialises it to
JSON, encrypts it with Fernet (AES-128-CBC + HMAC, the SQLCipher stand-in), and
only then writes the ciphertext blob to SQLite. Decryption happens only in
memory, on that device.

**Stage 2 — On-device models feed the app UI.**
[device.py](edge/device.py)'s `local_insights()` reads the decrypted
transactions back and runs four independent, cheap models (see
[Operations reference](#operations-reference--what-each-module-does) below):
**category totals**, **anomaly detection** ([anomaly.py](edge/anomaly.py)),
**recurring-payment detection** ([recurring.py](edge/recurring.py)) and a
**30-day forecast** ([forecast.py](edge/forecast.py)). These labels, flags and
forecasts are exactly what the Flutter app's UI would render — nothing here
has left the phone yet.

**Stage 3 — Two privacy-safe payloads are prepared for transmission.**
`EdgeDevice.training_tensors()` turns local transactions into numeric feature
vectors ([features.py](edge/features.py) — log-amount, cyclical time-of-day,
hashed-vendor one-hot, channel one-hot) plus integer category labels; these
tensors are what gets trained on locally and **never leave the device**.
Separately, `EdgeDevice.cloud_summary()` builds a `CloudSummary`: category
totals, a 24-bin hour histogram, a 7-bin weekday histogram, counts and totals —
plus any **user-uploaded group-split events** ("I split ₹450 with phone-B"),
which is the only row-level data the cloud path ever sees, and only because
the user explicitly logged it.

**Stage 4 — The federated training round (weights + biases only).**
The FL server ([server.py](federated/server.py)) runs the 11-step round
detailed below. Each participating device trains **locally** on its own
feature tensors for a few epochs ([client.py](federated/client.py) →
[model.py](federated/model.py)), then computes the delta between its new
weights and the global weights it started from. That delta is **L2 clipped**
([dp.py](federated/dp.py)'s `clip_delta`) so no single device can dominate or
leak disproportionate signal. By default (`config.DP_MODE = "distributed"`),
each client then adds **its own share of Gaussian noise — scaled by
`1/sqrt(n_participants)` — directly to its clipped delta, before it ever
leaves the device**; once SecAgg+ sums every participant's already-noised,
masked update, the aggregate carries exactly the same total noise variance a
single central draw would (`n` independent `N(0, σ²/n)` draws sum to
`N(0, σ²)`), but no unmasked, un-noised update is ever transmitted. (A legacy
`DP_MODE = "central"` — noise added once to the aggregate, server-side — is
also implemented for comparison.) Either way, masking under **SecAgg+**
([secure_agg.py](federated/secure_agg.py)) means the server only ever sees the
*sum* of everyone's masked update, never one device's own delta in the clear,
and an RDP accountant tracks the cumulative (ε, δ). The noisy averaged delta is
then applied to the global model (FedAvg). A **federated evaluation gate**
decides whether the round's update is accepted: every client scores the new
global model against its own held-out validation split and returns only its
accuracy and an *n_classes × n_classes* confusion matrix (both aggregates,
never the validation features); the server sums every client's confusion
matrix into one fleet-wide matrix and derives accuracy, macro/weighted F1,
precision and recall from it — accuracy ≥ 88% and the F1 figures are surfaced
on the dashboard's evaluation-gates panel.

**Stage 5 — Cloud does the deep, Palantir-style analysis.**
[aggregator.py](cloud/aggregator.py)'s `process_fleet()` is the fan-in point:
it takes every device's `CloudSummary` plus the FL server's trained global
model and round history, and:
  - builds the **group-split relational graph** in [graph.py](cloud/graph.py)
    (who pays whom, reciprocity, settlement delay, top settlers — NetworkX
    today, Neo4j/PyG-ready);
  - runs **knowledge distillation** in [distill.py](cloud/distill.py): the
    large, fleet-trained global model ("teacher") teaches a small mobile-sized
    "student" to mimic its soft probability outputs, compressing all of the
    population-level learning back into something a phone can run in well
    under a millisecond;
  - runs the **behavioural statistics engine** in
    [statistics.py](cloud/statistics.py): category economics (share of wallet,
    per-device spread, Gini), a vendor leaderboard with HHI concentration,
    transaction-amount distribution percentiles, timing patterns (peak
    hour/weekday, weekend share, salary-day effect), frequency & recurring
    commitment stats, savings-rate distribution, region-vs-population
    z-scores, category co-occurrence correlation, and k-means behavioural
    cohort segmentation — every figure derived from on-device aggregates
    (`CloudSummary`), never a raw row;
  - assembles the full **region / time-of-day / weekday / category** rollups
    plus a consolidated **evaluation-gates** panel (accuracy, macro-F1,
    anomaly-detector AUC, forecast MAPE, distilled latency — each against its
    Pipeline.pdf target) in [insights.py](cloud/insights.py) — this is the
    "detailed analysis" layer: cohort-level behavioural patterns (e.g. "this
    region overspends on weekends", "Food spend spikes at 9pm city-wide")
    become visible precisely because the cloud has *everyone's* aggregate, not
    just one user's;
  - persists a snapshot via [db.py](cloud/db.py) and writes
    `artifacts/dashboard.json`.

**Stage 6 — Insights flow back to the user and the business.**
The distilled student model is what would ship to the phone on its next app
sync, replacing the on-device category model with one that has effectively
learned from the whole fleet without ever seeing anyone else's data. The
aggregated dashboard ([dashboard/app.py](dashboard/app.py)) ships **three
pages**: the main KPI dashboard (`/`), a **behavioural analytics** page
(`/analytics`) surfacing every statistic from `cloud/statistics.py`, and an
**original-data-vs-dashboard** comparison page (`/compare`) that reconciles
the aggregated output against ground truth and reports the local-only-vs-
federated accuracy A/B test — all always aggregated, never one identifiable
user's transactions.

### The 11-step federated round, in sequence

```mermaid
sequenceDiagram
    participant S as FL Server
    participant D1 as Device 1
    participant D2 as Device 2
    participant DN as Device N

    Note over S: 1. Stratified client selection (region-balanced sample)
    S->>D1: 2. Dispatch global weights + biases
    S->>D2: 2. Dispatch global weights + biases
    S->>DN: 2. Dispatch global weights + biases

    Note over D1,DN: 3. Local training (a few epochs, own data only)
    Note over D1,DN: 4. Clip delta to bound sensitivity (L2 <= DP_CLIP_NORM), then\nADD this client's own noise share (DP_MODE=distributed) BEFORE upload

    D1->>S: 5. Upload masked, already-noised delta(W, b)
    D2->>S: 5. Upload masked, already-noised delta(W, b)
    DN->>S: 5. Upload masked, already-noised delta(W, b)

    Note over S: 6. SecAgg+ secure sum (pairwise masks cancel - no individual update ever visible)
    Note over S: 7. Sum of n independent noise shares = one central draw's variance; update RDP accountant
    Note over S: 8. FedAvg global model update
    Note over D1,DN: 9. Federated evaluation: each client scores the NEW global model on its\nown held-out split, returns accuracy + a confusion matrix (never features)
    Note over S: 9. Server sums confusion matrices -> accuracy / macro-F1 / precision / recall gate
    Note over S: 10. Distil global model into mobile student
    S-->>D1: 11. Rollout distilled student on next sync
    S-->>D2: 11. Rollout distilled student on next sync
    S-->>DN: 11. Rollout distilled student on next sync
```

---

## Operations reference — what each module does

### `edge/` — on-device layer (would run inside your Flutter app)

| File | Operation |
| --- | --- |
| [parser.py](edge/parser.py) | Regex-parses a raw bank/UPI SMS string into amount, vendor, channel (UPI/CARD/NETBANKING/WALLET/CASH) and credit-vs-debit, with best-effort timestamp extraction. |
| [storage.py](edge/storage.py) | `EncryptedStore` — SQLite table of `(ts, encrypted_blob)`. Every row is Fernet-encrypted (AES-128-CBC + HMAC) before it touches disk; decrypted only in memory. Stand-in for SQLCipher. |
| [features.py](edge/features.py) | Turns one transaction into a fixed-length numeric vector: scaled log-amount, sub-rupee fraction, cyclical (sin/cos) hour-of-day and day-of-week, weekend flag, round-amount flag, credit flag, a 128-dim **hashed-vendor** one-hot (MD5 hash trick — bounded feature space without sharing a vendor vocabulary across devices) and a channel one-hot. |
| [anomaly.py](edge/anomaly.py) | Robust **median/MAD Z-score**, computed *within each spend category* (so a ₹3,000 dinner is flagged but a ₹3,000 rent payment is not). Threshold from `config.ANOMALY_Z_THRESHOLD`. |
| [recurring.py](edge/recurring.py) | Groups debits by vendor, measures the coefficient of variation of the gaps between payments; low-variance, ≥3-occurrence groups are labelled `recurring` (rent, subscriptions, utilities), higher-variance frequent ones are labelled `frequent`. Estimates a monthly run-rate for each. |
| [forecast.py](edge/forecast.py) | Builds a dense daily-spend series, fits a **damped Holt linear-trend** model (an ARIMA(0,1,1)+drift analogue) plus a weekly seasonal multiplier, forecasts the next 30 days, and back-tests the last 7 days for a reportable MAPE. |
| [device.py](edge/device.py) | `EdgeDevice` — the per-phone orchestrator. `ingest()`/`ingest_json()` parse + encrypt + store; `local_insights()` runs all four on-device models for the app UI; `training_tensors()` returns the local `(X, y)` used **only** for local FL training; `cloud_summary()` builds the privacy-safe aggregate payload — category/vendor/channel totals, hour/weekday/day-of-month histograms, transaction-amount distribution stats, inter-transaction gap, weekend ratio, savings rate, a device-local anomaly-detector AUC, forecast MAPE, plus any user-logged group-split events — that is the only thing ever sent toward the cloud. |

### `federated/` — the central model's training layer

| File | Operation |
| --- | --- |
| [model.py](federated/model.py) | `SoftmaxClassifier` — a linear multinomial logistic-regression model (`W`: features×classes, `b`: classes). Chosen over a tree model specifically because FedAvg needs **differentiable, averageable** parameters. Exposes `get_flat()`/`set_flat()` for FL transport and `train()` for local mini-batch SGD. |
| [client.py](federated/client.py) | `FLClient` (Flower `NumPyClient` equivalent) — holds one device's local tensors *and* its own held-out validation split, receives the global flat weight vector, clones+trains a local model, computes `local_weights - global_weights`, clips it (`dp.clip_delta`) and — in the default `DP_MODE="distributed"` — adds its own share of Gaussian noise from a **persistent, never-reseeded** per-client generator before returning `(delta, n_examples)`. Its `evaluate()` scores a dispatched model against its own validation split and returns only accuracy + a confusion matrix. |
| [dp.py](federated/dp.py) | `clip_delta()` (L2-bounds sensitivity), `local_gaussian_noise()` (each client's `1/sqrt(n_participants)`-scaled noise share, added before transmission — the default), `gaussian_noise()` (legacy central-mode noise on the aggregate), and `RDPAccountant` — a from-scratch Rényi-DP moments accountant for the Sampled Gaussian Mechanism (the same analysis Opacus/TF-Privacy use) that converts accumulated rounds into a reportable (ε, δ) — identical regardless of which DP_MODE generated the noise. |
| [secure_agg.py](federated/secure_agg.py) | SecAgg+ emulation: every pair of participating clients derives a shared pairwise mask from a seeded PRNG; each client adds `+mask` for higher-id peers and `-mask` for lower-id peers, so summing all masked uploads makes every pairwise mask cancel exactly — the server only ever recovers the true sum, never one client's own delta. |
| [server.py](federated/server.py) | `FLServer.run_round()` implements steps 1-9 of the round: stratified (region-balanced) client selection, dispatch, collect clipped (and, by default, already client-noised) local deltas, SecAgg+ sum, FedAvg update (`SERVER_LR`-scaled), then **federated evaluation**: every client's confusion matrix (from `evaluate()`) is summed fleet-wide and turned into accuracy/macro-F1/precision/recall — no validation features are ever centralised. `train()` repeats this for `FL_ROUNDS` and keeps a full `RoundReport` history — including, per device, the exact weight-delta/bias-delta L2 norms transmitted that round (surfaced later as the dashboard's *Federated Exchange* panel) — plus a module-level `local_only_baseline()` demo utility that trains each device alone (same compute budget, no federation) against a pooled validation set, purely to quantify what federation adds. |

### `cloud/` — fleet-level, Palantir-style analysis

| File | Operation |
| --- | --- |
| [graph.py](cloud/graph.py) | Builds a `networkx.MultiDiGraph` from user-uploaded group-split events (payer → peer, amount, timestamp) and computes population-level `repayment_features()`: reciprocity rate, average settlement delay, top settlers, unsettled ratio. Only user-uploaded data feeds this path. |
| [distill.py](cloud/distill.py) | Knowledge distillation: samples a label-free synthetic feature pool, computes the teacher's (global model's) *soft* temperature-scaled probabilities as targets, trains a fresh, identically-shaped student model to match them, then reports student/teacher top-1 agreement and measured per-transaction inference latency against the `<=200-500ms` budget. |
| [statistics.py](cloud/statistics.py) | The **behavioural statistics engine**: category economics (share of wallet, per-device mean/std, Gini), a vendor leaderboard (top-by-spend/frequency + HHI concentration), transaction-amount distribution percentiles, timing patterns (peak hour/weekday, weekend share, day-of-month/salary-day effect), frequency & recurring-commitment stats, savings-rate distribution, region-vs-population z-scores, category co-occurrence correlation (Pearson), k-means behavioural cohort segmentation (z-scored discretionary-category shares), spend/income Gini inequality, and the anomaly-AUC / forecast-MAPE evaluation gates. Every input is an on-device aggregate from `CloudSummary` — never a raw row. |
| [reference.py](cloud/reference.py) | Demo/validation-only utility: builds a ground-truth fleet snapshot directly from the raw, pre-privacy `Transaction` records (bypassing the entire edge/cloud pipeline) so the `/compare` dashboard page can reconcile the aggregated output against the real underlying data — exists only because this prototype simulates the whole fleet in one process. |
| [insights.py](cloud/insights.py) | Merges every device's `CloudSummary` into fleet-wide category totals, hour/weekday histograms, per-region spend/income/top-category/avg-per-device rollups, federated round history (accuracy/macro-F1/ε per round), the *Federated Exchange* transparency panel, the full `behavioural_statistics` payload, and a consolidated `evaluation_gates` panel (accuracy, macro-F1, anomaly AUC, forecast MAPE, distilled latency — each with its target and PASS/REVIEW verdict). This is the single JSON payload the dashboard renders. |
| [db.py](cloud/db.py) | Persists dashboard snapshots and group-split events to a small on-disk cloud DB (`artifacts/cloud.db`), and can serve the latest snapshot back if `dashboard.json` isn't present. |
| [aggregator.py](cloud/aggregator.py) | The fan-in orchestrator: calls `graph` → `distill` → `statistics` → `insights` → `db`, then writes `artifacts/dashboard.json`. This is literally "the powerful model running locally or on cloud" from the brief — it's the one place that ever sees every device's aggregate at once. |

### `dashboard/` — the insights UI

| File | Operation |
| --- | --- |
| [app.py](dashboard/app.py) | Flask app; `GET /api/insights` serves the aggregated JSON payload (from `artifacts/dashboard.json`, falling back to the cloud DB), `GET /api/comparison` serves the original-vs-dashboard reconciliation payload; `GET /` renders the main dashboard, `GET /analytics` the behavioural-statistics page, `GET /compare` the comparison page. Never serves per-user raw rows. Runs on port `config.DASHBOARD_PORT` (default 5050, overridable via `BSI_DASHBOARD_PORT`) — 5000 collides with macOS's AirPlay Receiver. |
| [templates/index.html](dashboard/templates/index.html) | Chart.js dashboard: fleet KPIs, category/region/time-of-day/weekday charts, federated-training accuracy-vs-ε curve, the Federated Exchange table, group-split network metrics, privacy/governance panel. |
| [templates/analytics.html](dashboard/templates/analytics.html) | Behavioural analytics page: model evaluation gates, category economics table + share chart, vendor leaderboard + HHI, amount-distribution percentiles, timing patterns, frequency/recurring stats, salary-day chart, savings-rate distribution, regional z-score table, category correlation, spend/income Gini, and k-means behavioural cohorts. |
| [templates/compare.html](dashboard/templates/compare.html) | Original-data-vs-dashboard reconciliation page: raw ground-truth fleet totals side-by-side with the dashboard's aggregated output (should match to rounding), a region reconciliation table, the local-only-vs-federated accuracy evaluation matrix, and a handful of raw sample transactions (demo-only, clearly labelled as never transmitted in production). |

### Orchestration entry points

| File | Operation |
| --- | --- |
| [data/generate.py](data/generate.py) | Synthetic **non-IID** fleet generator: gives each simulated phone its own "spending personality" (favourite merchants, recurring bills, income cadence, occasional group-splits) and renders realistic bank-SMS strings, so the fleet mirrors the heterogeneous, limited-local-data condition real users would present. |
| [simulate.py](simulate.py) | Full pipeline over `N_DEVICES` (default 100) simulated phones: generate → edge ingest/insights → `FL_ROUNDS` federated rounds (prints accuracy/ε/gate per round) → cloud aggregation → dashboard snapshot. |
| [run_example.py](run_example.py) | The guided, narrated 2-phone version of the same pipeline reading from `examples/*.json`, printing every step of the journey including the exact weight/bias deltas each phone transmits. |

---

## Quick start

```powershell
# 1. Install runtime deps (recommended: inside a venv)
py -m pip install -r requirements.txt

# 2a. Small, inspectable 2-phone worked example (reads JSON expense files)
py run_example.py

#   ...or...

# 2b. Full federated pipeline over a 100-phone fleet (meets every gate)
py simulate.py

# 3. Launch the insights dashboard (reads whichever run wrote the snapshot)
py -m dashboard.app
#    open http://127.0.0.1:5050            (main dashboard)
#    open http://127.0.0.1:5050/analytics  (behavioural statistics engine)
#    open http://127.0.0.1:5050/compare    (original data vs. dashboard + eval matrix)
```

> Port defaults to **5050**, not 5000 — macOS's AirPlay Receiver permanently
> occupies 5000. Override with the `BSI_DASHBOARD_PORT` env var.

Both entry points write the aggregated snapshot to `artifacts/dashboard.json`
(and `artifacts/cloud.db`); the dashboard reads from there.

### React Native mobile app

The first React Native client now lives in [mobile_app](mobile_app). It
provides the Phase 1 app shell: manual JSON/SMS-shaped transaction input,
local-preview results, category totals, forecast/anomaly/recurring summaries,
training diagnostics, privacy-safe upload, and development round advance.

```powershell
cd mobile_app
npm install
npx tsc --noEmit
npx expo start
```

For an Android emulator, the API base URL defaults to `http://10.0.2.2:5000`.
For a physical phone on the same Wi-Fi, copy `mobile_app/.env.example` to
`mobile_app/.env`, replace the address with the computer's LAN IP, and restart
Expo after starting the backend with `BSI_DASHBOARD_HOST=0.0.0.0`.

The React Native app performs parsing, encrypted local storage, feature
generation, softmax training, clipping and distributed noise locally. The
`/api/mobile/local-preview` endpoint remains available only as a Python
reference/debug bridge; normal app uploads use `/api/mobile/summary` and
`/api/mobile/update` and never send raw transaction records.

Expo Go cannot read the device SMS inbox. The current app accepts exported or
pasted SMS records locally through the existing `sms` JSON field. Automatic
Android inbox ingestion requires a custom development/production build with a
native SMS reader and Android SMS permissions; iOS does not expose general SMS
inbox access to third-party apps.

### Flutter mobile app

The Flutter migration is in [mobile_flutter](mobile_flutter). It reads the
Android SMS inbox after permission is granted, filters completed transaction
messages, parses them locally, shows spend/category totals, and uploads only
an aggregate summary to the existing Flask API. The native Android bridge is
in [MainActivity.kt](mobile_flutter/android/app/src/main/kotlin/com/bsi/bsi_mobile/MainActivity.kt).

```powershell
cd mobile_flutter
flutter pub get
flutter run --dart-define=BSI_API_BASE_URL=http://192.168.1.5:5000
```

Build a debug APK with `flutter build apk --debug`. Android build output is
configured at `C:/bsi_flutter_build` because Flutter 3.32's Windows artifact
discovery misreads this workspace path when the Windows user directory
contains a space. The APK is written to
`C:/bsi_flutter_build/app/outputs/flutter-apk/app-debug.apk`; direct Gradle
builds can be run with `cd mobile_flutter/android; .\\gradlew.bat app:assembleDebug`.

### Mobile test adapter

The Flask app also exposes a small mobile-facing development adapter so a real
phone app can integrate without reimplementing the cloud pipeline first.
Open `http://127.0.0.1:5000/mobile` for a browser test bench that accepts the
existing JSON transaction format, including records containing raw SMS text.
The preview runs parsing, local insights, feature generation and local
training, then the upload button sends only the privacy-safe summary and flat
model delta.

Routes:

1. `GET /mobile` — browser test bench
2. `POST /api/mobile/local-preview` — local reference edge simulation
3. `GET /api/mobile/bootstrap`
4. `GET /api/mobile/status`
5. `POST /api/mobile/update`
6. `POST /api/mobile/summary`
7. `POST /api/mobile/round/advance`

To expose the server to phones on the same Wi-Fi:

```bash
. .venv/bin/activate
BSI_DASHBOARD_HOST=0.0.0.0 python -m dashboard.app
```

See `Mobile_Handoff_Pack.md` for the full handoff brief and
`examples/generate_mobile_test_vectors.py` for exact parity fixtures.

---

## End-to-end worked example — 2 phones from JSON

`run_example.py` is the guided, minimal demonstration the brief asks for: **two
phones, each with an expense history in JSON**, processed by the lightweight
on-device model, transmitting **weights + biases** to the central model, whose
output flows through the cloud pipeline to the dashboard.

**Input files** (regenerate with `py examples/make_example_data.py`):

- [examples/phone_a_expenses.json](examples/phone_a_expenses.json) — Phone A (Chennai)
- [examples/phone_b_expenses.json](examples/phone_b_expenses.json) — Phone B (Hyderabad)

**Expense record schema** (one array element = one transaction):

```json
{
  "ts": "2026-03-19T09:31",      // ISO timestamp
  "vendor": "KFC",                // merchant
  "amount": 263.21,               // INR
  "channel": "UPI",               // UPI | CARD | NETBANKING | WALLET | CASH
  "category": "Food",             // label (merchant-code / user-confirmed)
  "region": "Chennai",
  "is_credit": false,             // true for income
  "is_split": false,              // group-split event?
  "split_with": null,             // peer device id if a split
  "sms": "INR 263.21 paid to KFC (UPI) 19/03/2026 09:31. ..."  // optional raw SMS
}
```

**What the run prints (the data journey), step by step:**

1. **On-device** — each phone parses + encrypts its JSON, then runs the
   lightweight models: category totals, **recurring bills** (e.g. rent, Airtel),
   **anomalies** (σ-flagged spends), and a **30-day forecast**.
2. **Federated** — each phone trains locally and transmits only its **clipped
   weight-matrix delta (‖ΔW‖) and bias-vector delta (‖Δb‖)** — printed per phone
   — to the central model, which combines them under **SecAgg+**.
3. **Cloud pipeline** — builds the group-split relational graph, distils the
   global model to a mobile student, and assembles region/time/category insights.
4. **Dashboard** — the central output is written to `artifacts/dashboard.json`
   and rendered, including a **Federated Exchange** panel that shows exactly the
   weights/biases each phone sent.

> **Privacy note for the 2-phone case:** DP noise (whether drawn client-side
> under the default `DP_MODE="distributed"` or centrally) needs averaging
> across *many* clients to stay useful; with only two phones that averaging is
> impossible, so the example relies on **SecAgg+** and switches DP noise off
> (`config.DP_NOISE_MULTIPLIER = 0.0`). The full privacy budget (**ε ≈ 6 @
> ≥ 88 %** accuracy) is demonstrated by `py simulate.py` over the 100-phone
> fleet.

---

## What the full pipeline demonstrates

Running `simulate.py` over a **non-IID fleet of 100 simulated phones** produces
(seeded, reproducible) results that meet every gate in Pipeline.pdf:

| Evaluation gate (Pipeline.pdf) | Target | Achieved |
| --- | --- | --- |
| Category classification accuracy | ≥ 88% | ~90% (federated) vs. ~82-84% local-only-baseline — federation adds **+6 to +8 points** |
| Category macro-F1 / precision / recall | reported | macro-F1 ~0.82, precision ~0.89, recall ~0.80 (federated confusion-matrix evaluation) |
| Cumulative privacy budget (ε, δ) | small / agreed | ε ≈ 6.0 @ δ=1e-5 (identical whether noise is drawn centrally or client-side/"distributed") |
| Anomaly-detector AUC | ≥ 0.75 | ~0.999 (mean of each device's own local AUC vs. injected ground-truth anomalies) |
| Forecast MAPE (30-day, back-tested) | ≤ 15% | currently **not met** at daily-series granularity for a single sparse device (honestly reported — see note below) |
| Distilled student latency | ≤ 200–500 ms | < 1 ms/txn |
| Secure aggregation | no individual update visible | SecAgg+ enabled |

> **On the forecast MAPE gate:** a single device's *daily* spend series is
> sparse and bursty (a couple of transactions a day with occasional large
> recurring-bill spikes), which is inherently hard to forecast smoothly at
> daily granularity — this is reported honestly rather than hidden. The
> **30-day total** forecast (what the dashboard actually surfaces) is far more
> stable than any single day's prediction; population-level aggregate
> forecasting is a natural next improvement (see Project_Flow.md).

The dashboard surfaces: fleet KPIs, **category** breakdown, **time-of-day** and
**weekday** spend, **region-wise** rollups, **federated training** curves
(accuracy vs. privacy budget per round), a **Federated Exchange** panel (the
weights/biases each phone transmitted), **group-split settlement** metrics, a
**privacy & model governance** panel, plus two dedicated pages: **/analytics**
(the full behavioural-statistics engine — vendor leaderboard, cohorts,
correlations, Gini, timing/frequency patterns) and **/compare** (original data
vs. dashboard reconciliation + the local-only-vs-federated evaluation matrix).

---

## Privacy model (defence in depth)

1. **Raw data never leaves the device** — SMS is parsed and stored encrypted
   on-device; only weight deltas / aggregates are transmitted.
2. **Gradient clipping** bounds each client's contribution (sensitivity).
3. **Noise added before transmission** — by default (`DP_MODE="distributed"`),
   each client adds its own calibrated share of Gaussian noise to its clipped
   delta *before it ever leaves the device*; summed under SecAgg+, `n`
   independent `1/sqrt(n)`-scaled shares reconstitute exactly the variance a
   single central draw would provide — identical (ε, δ) guarantee, but no
   un-noised update is ever transmitted, even under SecAgg+. A legacy
   `DP_MODE="central"` (noise added once, server-side, to the aggregate) is
   also available for comparison.
4. **SecAgg+** hides every individual update — the server only ever sees the
   masked sum (defeats gradient-leakage attacks).
5. **RDP accountant** tracks the cumulative (ε, δ) budget across rounds; the
   evaluation gate enforces it.
6. **Federated evaluation** — the accuracy/F1 gate is computed from per-client
   confusion matrices summed fleet-wide; validation *features* are never
   centralised, only the resulting aggregate counts.
7. **Dashboard shows aggregates only** — never individual-level rows. The one
   exception is the `/compare` page's illustrative raw-sample-transactions
   panel, explicitly labelled as a single-process simulation artifact that
   would not exist in a real deployment.

---

## Project layout

```
config.py              # all tunables (taxonomy, FL round, DP mode/params, gates)
data/generate.py       # synthetic non-IID multi-region fleet generator (per-device personas)
edge/                  # on-device layer (parser, features, models, storage, device)
federated/             # FL layer (model, dp, secure_agg, client, server)
cloud/                 # cloud layer (graph, distill, statistics, reference, insights, db, aggregator)
dashboard/             # Flask + Chart.js insights dashboard (/, /analytics, /compare)
examples/              # 2-phone worked example
  make_example_data.py #   regenerate the two JSON expense files
  phone_a_expenses.json
  phone_b_expenses.json
run_example.py         # guided 2-phone end-to-end demo (JSON -> dashboard)
simulate.py            # full 100-phone end-to-end orchestration (+ baseline + comparison artifact)
artifacts/             # generated snapshots (dashboard.json, comparison.json, cloud.db)
```

---

## From this prototype to your Flutter app

The point of this repository is that it already *is* the backend and
on-device logic for exactly the product you described. Nothing conceptually
changes moving from this Python simulation to your real Flutter Android app —
only the runtime each piece executes in:

| This repo (today) | Your production system | Notes |
| --- | --- | --- |
| `edge/parser.py`, `edge/storage.py`, `edge/features.py` | On-device Dart/Flutter code (or a small platform-channel/native module) reading device SMS / manually-logged expenses, storing them in SQLCipher for Flutter (`sqlcipher_flutter_libs`) or encrypted Hive | Same parse → encrypt → store shape; `EncryptedStore` here is a direct stand-in for SQLCipher. |
| `edge/anomaly.py`, `edge/recurring.py`, `edge/forecast.py` | Re-implemented once in Dart — they are small, rule-based/statistical, no ML runtime needed | Cheap enough to port verbatim; no training involved, just per-device statistics. |
| `federated/model.py`'s `SoftmaxClassifier` | A TensorFlow Lite (or ONNX) model bundled in the app, retrained locally with TFLite's on-device training API (or a hand-rolled SGD step over the same flat weight/bias vector, exactly like `model.train()` here) | Keep the model tiny and linear/shallow — that is *why* the prototype chose softmax over XGBoost: it must be differentiable and produce a flat, averageable weight vector. |
| `federated/client.py`'s clip + delta | A background WorkManager/Isolate job in the app: load cached global weights, run a few local SGD epochs on the phone's own feature vectors, compute `delta = new_weights - global_weights`, L2-clip it | Runs on a schedule (nightly, on Wi-Fi + charging) — this is the brief's "install a lightweight model... pass on the weights and biases" step. |
| Uploading the delta to `federated/server.py` | An HTTPS POST from the app to your backend endpoint (Cloud Function / FastAPI / Firebase) carrying only the clipped weight/bias delta array, ideally over TLS | This is the only network call the ML side makes; the payload is a small float array, never a transaction. |
| `federated/server.py`, `secure_agg.py`, `dp.py` | A backend service — "locally or on the cloud" exactly as you described — implementing FedAvg + SecAgg+ + DP, e.g. via Flower (`flwr`) for orchestration and Opacus/TF-Privacy for the DP accountant | The prototype's numpy re-implementation already matches this logic 1:1; swapping in `flwr` is mostly wiring, not a redesign. |
| `cloud/graph.py`, `cloud/distill.py`, `cloud/insights.py` | Your powerful central model — the Palantir-style detailed-analysis layer. Runs anywhere with real compute: builds the relational graph (Neo4j at scale), does knowledge distillation, produces the deep behavioural analytics | Where you'd add richer models later (GNNs over the group-split graph, multi-task shared-encoder, sequence models over each user's spend timeline) without ever touching raw user data — the fleet only ever hands it aggregates + weight deltas. |
| Distilled model rollout | Bundled into your next app update, or pulled via a lightweight remote-config/model-download step in Flutter (e.g. Firebase Remote Config pointing at a `.tflite` file) | Mirrors `cloud/distill.py` → `edge/device.py`'s category model in this repo. |
| `dashboard/` | Your own internal analytics dashboard (or reuse this Flask + Chart.js app as-is, pointed at your production `cloud.db`) | Useful during development even before the Flutter app exists — validate the whole pipeline's behavioural insights using synthetic/JSON data exactly as `run_example.py` and `simulate.py` do today. |

**Suggested build order if you implement this for real:**

1. Keep using this repo to validate the statistics and the federated math
   (accuracy/ε/latency gates) against your real expense-category taxonomy
   before writing a line of Flutter/Dart.
2. Port `edge/parser.py` + `edge/storage.py` behaviour into Flutter (SMS
   reading / manual entry → SQLCipher). Ship the **on-device insights only**
   first (anomaly/recurring/forecast) — that alone is a shippable v1 with zero
   networking.
3. Add the TFLite category model + the nightly weight-delta upload job. Stand
   up a minimal backend that just does FedAvg (skip DP/SecAgg+ for an MVP, as
   Technologies.pdf itself suggests: *"Can use TLS in MVP and then add Secure
   Aggregation later"*).
4. Layer in SecAgg+ and central DP once you have a real user base large enough
   for the privacy accounting to be meaningful — DP needs *many* clients per
   round to average noise away (see the 2-phone caveat above).
5. Build out the cloud analysis layer (`cloud/graph.py`, `insights.py`)
   against your real group-split feature and real transaction volume, and
   stand up the dashboard for your own product/growth team.

---

## Extending toward production (Python side)

- Replace the numpy softmax with the Technologies.pdf **shared-encoder
  multi-task** model (category + anomaly + forecast heads) in PyTorch.
- Swap the emulations for **flwr**, **Opacus**, **statsmodels**, **XGBoost**.
- Move group-split storage to **Neo4j** and learning to a **PyG GNN**.
- Add **MLflow** for model + privacy-budget versioning and the
  **membership-inference self-test** to the evaluation gate.
- Ship the on-device layer as an Android app (SQLCipher + TFLite student
  model) — see [From this prototype to your Flutter app](#from-this-prototype-to-your-flutter-app)
  above.
# BSI_Engine
