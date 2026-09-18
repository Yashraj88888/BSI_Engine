# Mobile App Handoff Pack

This document is the implementation brief for the phone-app engineer. It is
meant to be sent as-is.

## Goal

Build a phone app where:

1. raw transactions stay on device,
2. local insights run on device,
3. local model training runs on device,
4. only clipped and already-noised deltas are uploaded,
5. privacy-safe aggregate summaries refresh the central dashboard.

The Python repository already implements the full analytics and federated
prototype. The mobile app needs to become the real edge client.

## Canonical files

Use these files as the source of truth:

1. `edge/features.py`
   Exact feature vector contract.
2. `federated/model.py`
   Exact model shape and flat-parameter layout.
3. `federated/client.py`
   Exact local update ordering.
4. `federated/dp.py`
   Clipping and differential privacy math.
5. `edge/device.py`
   Privacy-safe summary payload structure.
6. `dashboard/app.py`
   Ready backend endpoints for the mobile app.
7. `cloud/mobile_sync.py`
   Server-side state adapter for real-device testing.
8. `simulate.py`
   Canonical end-to-end behavior.

## Non-negotiable contracts

### Feature contract

Feature dimension is 143.

Feature layout:

1. 10 dense numeric features
2. 128 hashed-vendor slots
3. 5 channel one-hot slots

Dense feature order:

1. `log_amount`
2. `amount_frac`
3. `hour_sin`
4. `hour_cos`
5. `dow_sin`
6. `dow_cos`
7. `is_weekend`
8. `day_of_month`
9. `is_round_amount`
10. `is_credit`

Vendor hashing must be:

1. lower-case vendor,
2. trim whitespace,
3. MD5 of UTF-8 bytes,
4. modulo 128.

Channel order must remain:

1. `UPI`
2. `CARD`
3. `NETBANKING`
4. `WALLET`
5. `CASH`

### Model contract

1. Classes: 11
2. Model type: multinomial softmax linear classifier
3. Flat parameter length: 1584
4. Weight matrix shape: 143 x 11
5. Bias vector shape: 11
6. Flat layout: weights first, bias last

### Privacy contract

The mobile client must do this exact sequence:

1. fetch global model,
2. train locally,
3. compute `delta = local_flat - global_flat`,
4. clip delta to configured L2 norm,
5. add local Gaussian noise if `DP_MODE == distributed`,
6. upload only the noised clipped delta.

The app must never upload raw rows, local feature matrices, or labels.

## Recommended mobile stack

Use this stack first:

1. React Native with Expo for UI and app packaging.
2. SQLite for local transaction storage.
3. Platform secure storage or Android Keystore for the encryption key.
4. Dart implementation of the current softmax model first.
5. HTTPS REST integration against the existing Flask backend.

Why this is the right first step:

1. the model is small enough that TFLite is not required for the first test,
2. parity with the Python code is easier to prove in TypeScript,
3. the backend analytics and dashboard are already built.

Future upgrade path:

1. migrate model runtime to TFLite or ONNX Runtime Mobile,
2. replace the development sync adapter with a hardened FL service,
3. replace secure-aggregation emulation with real cryptographic SecAgg+.

## What the mobile engineer should build

### Local app responsibilities

1. local encrypted transaction storage,
2. ingestion flow for test transactions or bank SMS,
3. exact feature-vector generation,
4. local inference,
5. local training,
6. DP-noised delta upload,
7. privacy-safe summary upload,
8. a training diagnostics screen.

### Training diagnostics screen

This must show:

1. local training example count,
2. local validation example count,
3. loss before training,
4. loss after training,
5. delta norm before clipping,
6. delta norm after clipping,
7. local noise multiplier,
8. round id,
9. model version,
10. upload timestamp and result.

This screen is important because it proves that training happened on device.

## Backend endpoints already implemented

These routes are available from the existing Flask app.

### `GET /api/mobile/bootstrap`

Purpose:

1. fetch the latest global model,
2. fetch immutable contract metadata,
3. know the currently open round and model version.

Returns:

```json
{
  "round_id": 1,
  "model_version": 1,
  "global_flat": [0.0],
  "config": {
    "feature_dim": 143,
    "n_classes": 11,
    "params_len": 1584,
    "channels": ["UPI", "CARD", "NETBANKING", "WALLET", "CASH"],
    "categories": ["Food", "Groceries", "Transport", "Shopping", "Utilities", "Entertainment", "Health", "Rent", "Transfer", "Income", "Misc"],
    "vendor_hash_dim": 128,
    "dp_clip_norm": 2.0,
    "dp_noise_multiplier": 1.2,
    "dp_delta": 1e-05,
    "dp_mode": "distributed",
    "local_epochs": 10,
    "local_lr": 0.6,
    "local_batch": 32,
    "server_lr": 2.0
  }
}
```

### `GET /api/mobile/status`

Purpose:

1. inspect server state,
2. know how many updates are queued,
3. know whether dashboard artifacts exist.

### `POST /api/mobile/update`

Purpose:

Upload one phone's already-clipped, already-noised local delta.

Payload shape:

```json
{
  "device_id": "phone-a",
  "region": "Bengaluru",
  "round_id": 1,
  "model_version": 1,
  "n_examples": 180,
  "feature_dim": 143,
  "n_classes": 11,
  "params_len": 1584,
  "delta_flat": [0.0],
  "clip_norm": 2.0,
  "noise_multiplier": 1.2,
  "dp_mode": "distributed",
  "app_version": "0.1.0",
  "eval_examples": 28,
  "confusion_matrix": [[0]]
}
```

Notes:

1. `confusion_matrix` is optional but strongly recommended.
2. If supplied, it must be 11 x 11.
3. This lets the backend compute accuracy and macro-F1 for dashboard history.
4. Submitting another update from the same device for the same open round
   replaces its previous pending update.

### `POST /api/mobile/summary`

Purpose:

Upload the privacy-safe summary used to refresh dashboard aggregates.

Minimal payload:

```json
{
  "device_id": "phone-a",
  "region": "Bengaluru",
  "category_totals": {"Food": 1200.0},
  "hour_histogram": [0.0],
  "dow_histogram": [0.0],
  "n_transactions": 210,
  "total_spend": 14000.0,
  "total_income": 38000.0,
  "anomaly_count": 3,
  "recurring_monthly": 6500.0,
  "forecast_next_30d": 15800.0
}
```

Optional fields should mirror `CloudSummary` in `edge/device.py`.

### `POST /api/mobile/round/advance`

Purpose:

Aggregate the currently pending updates into a new global model version.

Body:

```json
{
  "min_updates": 2
}
```

Behavior:

1. averages queued deltas,
2. applies server learning rate,
3. increments round id,
4. increments model version,
5. rebuilds dashboard snapshot if summaries exist.

This is a development adapter, not a production FL coordinator.

## Suggested implementation order

### Phase 1

1. local database,
2. local transaction list UI,
3. exact feature generation,
4. parity checks against Python fixtures.

### Phase 2

1. bootstrap fetch,
2. local inference,
3. prediction parity checks.

### Phase 3

1. local training split,
2. training loop,
3. flat delta generation,
4. clipping,
5. training diagnostics screen.

### Phase 4

1. local noise injection,
2. update upload,
3. summary upload,
4. round advance after two or more devices upload.

### Phase 5

1. real two-phone Wi-Fi test,
2. verify model-version advance,
3. verify dashboard refresh,
4. verify no raw data left the devices.

## How to run the backend for device testing

Local laptop-only mode:

```bash
. .venv/bin/activate
python -m dashboard.app
```

LAN-visible mode for phones on the same Wi-Fi:

```bash
. .venv/bin/activate
BSI_DASHBOARD_HOST=0.0.0.0 python -m dashboard.app
```

Then the phone app should call the laptop's LAN IP with these routes:

1. `/api/mobile/bootstrap`
2. `/api/mobile/update`
3. `/api/mobile/summary`
4. `/api/mobile/round/advance`
5. `/api/mobile/status`

Dashboard pages remain available at:

1. `/`
2. `/analytics`
3. `/compare`

## Fixture generator

Run this to generate exact parity fixtures for the mobile implementation:

```bash
. .venv/bin/activate
python examples/generate_mobile_test_vectors.py
```

It writes `artifacts/mobile_test_vectors.json` containing:

1. model and feature contract values,
2. canonical sample transactions,
3. exact feature vectors,
4. a sample summary payload.

## Acceptance criteria

The mobile work is correct only if all of these pass:

1. feature vectors match Python fixtures exactly,
2. uploaded `delta_flat` length is 1584,
3. uploaded `feature_dim` is 143,
4. uploaded `n_classes` is 11,
5. uploaded DP parameters match the backend config,
6. no raw rows or feature matrices are uploaded,
7. two devices can submit updates for one round,
8. round advance produces a new model version,
9. dashboard rebuild succeeds after summary uploads,
10. training diagnostics are visible in the app.

## Common failure modes

1. channel order mismatch,
2. vendor hash mismatch,
3. sending full weights instead of deltas,
4. adding DP noise on the server while claiming local DP,
5. reseeding RNG incorrectly every round,
6. aggregating stale model versions,
7. accidentally uploading raw transactions.

## Caveats

This adapter intentionally does not yet do:

1. auth or device attestation,
2. real cryptographic secure aggregation,
3. Byzantine-robust aggregation,
4. replay protection,
5. production MLOps and staged rollout.

Those are next-stage hardening tasks, not blockers for initial real-device
integration.