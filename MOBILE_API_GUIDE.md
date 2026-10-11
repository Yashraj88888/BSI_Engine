# BSI Engine — Mobile App Integration Guide

This guide is for the mobile app developer building the Android / Flutter client for the **Behavioural Spend Insights (BSI) Engine**.

---

## 1. Server URLs & Port Connection Guide

Depending on whether you are connecting your mobile app to the **Live Render Cloud** or a **Local Development Server**, use the corresponding Base URL and Port:

### Option A: Live Cloud Server on Render (RECOMMENDED)
No port number needed in the URL (uses standard HTTPS port 443 with Cloudflare SSL):
```text
BASE_URL = "https://bsi-engine.onrender.com"
```
* **Port:** `443` (Default HTTPS — do **not** add `:443` to the URL).
* **Works on:** Any physical Android/iOS phone over 4G/5G, college Wi-Fi, or emulator. Zero configuration required.

---

### Option B: Localhost Development Server (Port 5050)
If you run the Python backend locally on your laptop (`py -m dashboard.app`):
* **Default Local Port:** `5050`

| Environment | Base URL to use in Mobile Code | Notes / Commands |
| :--- | :--- | :--- |
| **Android Emulator** | `http://10.0.2.2:5050` | `10.0.2.2` is Android emulator's alias for your laptop's `127.0.0.1`. |
| **iOS Simulator** | `http://127.0.0.1:5050` | iOS simulator shares localhost with your Mac. |
| **Physical Phone (USB Cable)** | `http://127.0.0.1:5050` | Run in terminal: `adb reverse tcp:5050 tcp:5050` to route phone port 5050 to your laptop. |
| **Physical Phone (Same Wi-Fi)** | `http://<YOUR_LAPTOP_IP>:5050` | e.g. `http://192.168.1.15:5050`. Laptop and phone must be on the same Wi-Fi. |

> **Android Cleartext Note for Local Testing:** If testing on `http://` locally (instead of Render's `https://`), ensure `android:usesCleartextTraffic="true"` is set inside your `AndroidManifest.xml`. On Render's `https://bsi-engine.onrender.com`, this is not needed!

---

## 2. API Endpoints Overview

| Action | Method | Path | Description |
| :--- | :--- | :--- | :--- |
| **Bootstrap** | `GET` | `/api/mobile/bootstrap` | Download latest global model weights & configuration |
| **Sync Status** | `GET` | `/api/mobile/status` | Check server round and pending updates queue |
| **Upload Delta** | `POST` | `/api/mobile/update` | Submit on-device clipped & DP-noised weight delta |
| **Upload Summary** | `POST` | `/api/mobile/summary` | Submit privacy-preserving spend histograms |
| **Advance Round** | `POST` | `/api/mobile/round/advance` | Trigger server FedAvg consensus aggregation |
| **Health Check** | `GET` | `/api/v1/health` | Verify server liveness |

---

## 3. Detailed Endpoint Specs & JSON Payloads

### Endpoint 1: Bootstrap Model (Download Global Weights)
Call this on app startup or when checking for model updates.

* **Request:** `GET /api/mobile/bootstrap`
* **Response (HTTP 200):**
```json
{
  "round_id": 1,
  "model_version": 1,
  "global_flat": [
    0.003047, -0.010399, 0.007504, ...
  ],
  "config": {
    "feature_dim": 143,
    "n_classes": 11,
    "params_len": 1584,
    "channels": ["UPI", "CARD", "NETBANKING", "WALLET", "CASH"],
    "categories": [
      "Food", "Groceries", "Transport", "Shopping", "Utilities",
      "Entertainment", "Health", "Rent", "Transfer", "Income", "Misc"
    ],
    "vendor_hash_dim": 128,
    "dp_clip_norm": 2.0,
    "dp_noise_multiplier": 1.2,
    "dp_delta": 0.00001,
    "dp_mode": "distributed",
    "local_epochs": 12,
    "local_lr": 0.65,
    "local_batch": 16,
    "server_lr": 2.2
  },
  "server": {
    "host": "0.0.0.0",
    "port": 5050,
    "pending_updates": 0,
    "known_devices": 100
  }
}
```

* **How to unpack `global_flat` on Mobile:**
  - Length is exactly **1,584 floats**.
  - Weights $W$: First $143 \times 11 = 1,573$ floats (shape $143 \times 11$).
  - Biases $b$: Remaining $11$ floats (shape $11$).

---

### Endpoint 2: Submit Weight Delta (Local Training Upload)
After the phone trains locally on new transactions via Mini-Batch SGD, it clips the update ($L_2 \le 2.0$), adds calibrated Gaussian noise ($\sigma = 1.2$), and submits the delta.

* **Request:** `POST /api/mobile/update`
* **Headers:** `Content-Type: application/json`
* **Body:**
```json
{
  "device_id": "phone_alpha_01",
  "region": "Bengaluru",
  "round_id": 1,
  "model_version": 1,
  "n_examples": 180,
  "params_len": 1584,
  "feature_dim": 143,
  "n_classes": 11,
  "clip_norm": 2.0,
  "noise_multiplier": 1.2,
  "dp_mode": "distributed",
  "delta_flat": [
    -0.0012, 0.0041, -0.0003, ...
  ],
  "eval_examples": 30,
  "eval_accuracy": 0.9167,
  "confusion_matrix": [
    [5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1]
  ]
}
```

* **Response (HTTP 200):**
```json
{
  "accepted": true,
  "device_id": "phone_alpha_01",
  "pending_updates": 1,
  "round_id": 1
}
```

---

### Endpoint 3: Submit Privacy-Preserving Summary
Transmits coarse category aggregates and histograms to hydrate the dashboard. **Never send individual transactions.**

* **Request:** `POST /api/mobile/summary`
* **Headers:** `Content-Type: application/json`
* **Body:**
```json
{
  "device_id": "phone_alpha_01",
  "region": "Bengaluru",
  "n_transactions": 210,
  "total_spend": 54200.00,
  "total_income": 85000.00,
  "anomaly_count": 3,
  "recurring_monthly": 28000.00,
  "forecast_next_30d": 56400.00,
  "category_totals": {
    "Food": 8200.0,
    "Groceries": 6400.0,
    "Transport": 3100.0,
    "Shopping": 4500.0,
    "Utilities": 4200.0,
    "Entertainment": 1800.0,
    "Health": 1200.0,
    "Rent": 22000.0,
    "Transfer": 2800.0,
    "Income": 85000.0,
    "Misc": 0.0
  },
  "hour_histogram": [
    0, 0, 0, 0, 0, 0, 2, 5, 8, 12, 18, 22,
    25, 20, 15, 14, 18, 24, 16, 12, 8, 5, 3, 0
  ],
  "dow_histogram": [28, 30, 32, 29, 35, 42, 34],
  "split_events": [
    {
      "event_id": "evt_991",
      "counterparty": "Rohan",
      "amount": 450.00,
      "settled": true
    }
  ]
}
```

* **Response (HTTP 200):**
```json
{
  "accepted": true,
  "device_id": "phone_alpha_01",
  "known_devices": 1
}
```

---

### Endpoint 4: Trigger Round Advance (FedAvg Consensus)
Advances the round once sufficient devices have submitted deltas (default threshold: $\ge 2$ updates).

* **Request:** `POST /api/mobile/round/advance`
* **Body:**
```json
{
  "min_updates": 1
}
```
* **Response (HTTP 200):**
```json
{
  "advanced": true,
  "completed_round": 1,
  "next_round_id": 2,
  "next_model_version": 2,
  "participants": 2,
  "accuracy": 0.9167,
  "macro_f1": 0.8842,
  "epsilon": 6.007
}
```

---

## 4. On-Device 143-Dimensional Feature Contract

Every transaction parsed on the phone must be mapped into a `Float32List` of length **143**:

```
Index 0–9   : 10 Dense Features
Index 10–137: 128 Hashed Vendor Slots
Index 138–142: 5 Payment Channel One-Hots
```

### Dart / Kotlin Feature Extraction Spec:

1. **Dense Features (Indices 0–9):**
   - `0`: $\log_{10}(\text{amount} + 1) / 12.0$
   - `1`: Fractional paisa component: $(\text{amount} - \lfloor \text{amount} \rfloor)$
   - `2`: Round number flag: `1.0` if `amount % 100 == 0` else `0.0`
   - `3`: Diurnal $\sin$: $\sin(2\pi \times \text{hour} / 24)$
   - `4`: Diurnal $\cos$: $\cos(2\pi \times \text{hour} / 24)$
   - `5`: Weekly $\sin$: $\sin(2\pi \times \text{dow} / 7)$ where Monday=0
   - `6`: Weekly $\cos$: $\cos(2\pi \times \text{dow} / 7)$
   - `7`: Weekend flag: `1.0` if Saturday or Sunday else `0.0`
   - `8`: Day of month: $\text{day} / 31.0$
   - `9`: Flow direction: `1.0` if Credit, `-1.0` if Debit

2. **Hashed Vendor Slots (Indices 10–137, 128 bins):**
   - Clean vendor string (trim, uppercase).
   - Compute hash: `slot = MD5(vendor_clean) % 128`
   - Set index `10 + slot = 1.0` (all other 127 slots are `0.0`).

3. **Payment Channel Slots (Indices 138–142, 5 bins):**
   - Channels order: `["UPI", "CARD", "NETBANKING", "WALLET", "CASH"]`
   - Set the active channel index to `1.0` (all others `0.0`).

---

## 5. On-Device Softmax Inference Formula

To classify a transaction locally in Dart:
```dart
List<double> predictProbs(List<double> x, List<double> flatWeights) {
  const int nFeatures = 143;
  const int nClasses = 11;
  
  // Unpack weights W (143 x 11) and bias b (11)
  List<double> logits = List.filled(nClasses, 0.0);
  
  for (int c = 0; c < nClasses; c++) {
    double sum = flatWeights[143 * 11 + c]; // bias
    for (int f = 0; f < nFeatures; f++) {
      sum += x[f] * flatWeights[f * nClasses + c];
    }
    logits[c] = sum;
  }
  
  // Softmax
  double maxLogit = logits.reduce((a, b) => a > b ? a : b);
  List<double> exps = logits.map((l) => exp(l - maxLogit)).toList();
  double sumExps = exps.reduce((a, b) => a + b);
  return exps.map((e) => e / sumExps).toList();
}
```

---

## 6. Quick cURL Test to Verify Server Connectivity

Test your deployed server with this command:

```bash
curl -i https://<YOUR-RENDER-URL>/api/mobile/bootstrap
```

If it returns HTTP 200 with `round_id` and `global_flat`, your cloud backend is live and ready for mobile communication!
