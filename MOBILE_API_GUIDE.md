# BSI Engine — Mobile App Integration Guide & Federated Pipeline Spec

This guide is the complete developer manual for the mobile app developer building the **Android / Flutter client** for the **Behavioural Spend Insights (BSI) Engine**.

It covers the complete lifecycle:
1. **Bootstrap:** Fetching global weights from Render.
2. **On-Device Storage & Local Inference:** Categorizing expenses offline in $<1\text{ ms}$.
3. **On-Device Training:** Running Mini-Batch SGD, $L_2$ norm clipping, and Differential Privacy noise addition.
4. **Federated Cloud Sync:** Uploading parameter deltas and privacy-safe summaries to Render.
5. **Dashboard Reflection:** How the server aggregates updates and automatically refreshes the Render web console.

---

## 1. Server URLs & Network Connection Matrix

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
If running the Python backend locally on your laptop (`py -m dashboard.app`):
* **Default Local Port:** `5050`

| Environment | Base URL to use in Mobile Code | Notes / Commands |
| :--- | :--- | :--- |
| **Android Emulator** | `http://10.0.2.2:5050` | `10.0.2.2` is Android emulator's alias for your laptop's `127.0.0.1`. |
| **iOS Simulator** | `http://127.0.0.1:5050` | iOS simulator shares localhost with your Mac. |
| **Physical Phone (USB Cable)** | `http://127.0.0.1:5050` | Run in terminal: `adb reverse tcp:5050 tcp:5050` to route phone port 5050 to your laptop. |
| **Physical Phone (Same Wi-Fi)** | `http://<YOUR_LAPTOP_IP>:5050` | e.g. `http://192.168.1.15:5050`. Laptop and phone must be on the same Wi-Fi. |

> **Android Cleartext Note for Local Testing:** If testing on `http://` locally (instead of Render's `https://`), ensure `android:usesCleartextTraffic="true"` is set inside your `AndroidManifest.xml`. On Render's `https://bsi-engine.onrender.com`, this is not needed!

---

## 2. End-to-End Federated Data Journey

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              THE 5-STEP MOBILE DATA JOURNEY                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Step 1 : Phone calls GET /api/mobile/bootstrap -> saves global_flat (1,584 floats).    │
│ Step 2 : Phone ingests SMS -> extracts 143-D features -> runs offline Softmax (<1 ms).  │
│ Step 3 : Phone trains locally (Mini-Batch SGD) -> clips L2 norm -> adds DP noise.      │
│ Step 4 : Phone sends delta to POST /api/mobile/update & summary to /api/mobile/summary.│
│ Step 5 : Phone / server triggers POST /api/mobile/round/advance -> Dashboard updates!  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. API Endpoints Specification

| Action | Method | Path | Description |
| :--- | :--- | :--- | :--- |
| **Bootstrap** | `GET` | `/api/mobile/bootstrap` | Download latest global model weights & configuration |
| **Sync Status** | `GET` | `/api/mobile/status` | Check server round and pending updates queue |
| **Upload Delta** | `POST` | `/api/mobile/update` | Submit on-device clipped & DP-noised weight delta |
| **Upload Summary** | `POST` | `/api/mobile/summary` | Submit privacy-preserving spend histograms |
| **Advance Round** | `POST` | `/api/mobile/round/advance` | Trigger server FedAvg consensus aggregation |
| **Health Check** | `GET` | `/api/v1/health` | Verify server liveness |

---

### Endpoint 1: Bootstrap Model (Download Global Weights)
Call this on app startup or when checking for model updates.

* **Request:** `GET /api/mobile/bootstrap`
* **Response (HTTP 200):**
```json
{
  "round_id": 1,
  "model_version": 1,
  "global_flat": [
    0.003047, -0.010399, 0.007504, 0.009405, ...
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
  - Weights $W$: First $143 \times 11 = 1,573$ floats (flattened matrix of shape $143 \times 11$).
  - Biases $b$: Remaining $11$ floats (vector of shape $11$).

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
  "known_devices": 101
}
```

---

### Endpoint 4: Trigger Round Advance (FedAvg Consensus)
Advances the round once devices have submitted deltas (can be called with `min_updates: 1` during testing).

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
  "participants": 1,
  "accuracy": 0.9167,
  "macro_f1": 0.8842,
  "epsilon": 6.007
}
```

> **Automatic Dashboard Update:** Whenever `advance_round` executes, the backend immediately calls `rebuild_dashboard_snapshot()`. When you refresh `https://bsi-engine.onrender.com/`, the new round, accuracy, and spend graphs are live!

---

## 4. On-Device 143-Dimensional Feature Contract

Every transaction parsed on the phone must be mapped into a float array of length **143**:

```
Index 0–9   : 10 Dense Statistical & Temporal Features
Index 10–137: 128 Hashed Vendor Slots
Index 138–142: 5 Payment Channel One-Hots
```

### Dart / Kotlin Extraction Logic:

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
   - Compute MD5 hash: `slot = MD5(vendor_clean) % 128`.
   - Set index `10 + slot = 1.0` (all other 127 slots are `0.0`).

3. **Payment Channel Slots (Indices 138–142, 5 bins):**
   - Order: `["UPI", "CARD", "NETBANKING", "WALLET", "CASH"]`
   - Set the active channel index to `1.0` (all others `0.0`).

---

## 5. On-Device Training (Mini-Batch SGD & DP Noise)

Here is the exact reference logic for training locally on the smartphone:

```dart
// 1. Local Mini-Batch SGD Training
// X: [N, 143], y: [N] (integers 0..10)
List<double> W = List.from(initialW); // length 1573 (143 x 11)
List<double> b = List.from(initialB); // length 11

const double lr = 0.65;
const int epochs = 12;
const int batchSize = 16;

for (int ep = 0; ep < epochs; ep++) {
  for (int i = 0; i < N; i += batchSize) {
    // Forward pass: compute softmax probabilities
    // Backward pass: gradient = P(y) - 1 for true class, P(y) for others
    // Update W and b via gradient descent
  }
}

// 2. Compute Raw Delta
List<double> rawDeltaW = List.generate(1573, (i) => W[i] - initialW[i]);
List<double> rawDeltaB = List.generate(11, (i) => b[i] - initialB[i]);
List<double> rawDelta = [...rawDeltaW, ...rawDeltaB]; // length 1584

// 3. L2 Norm Gradient Clipping (Bound Sensitivity C = 2.0)
double l2Norm = sqrt(rawDelta.map((d) => d * d).reduce((a, b) => a + b));
const double clipNorm = 2.0;
double scale = (l2Norm > clipNorm) ? (clipNorm / l2Norm) : 1.0;
List<double> clippedDelta = rawDelta.map((d) => d * scale).toList();

// 4. Add Distributed Differential Privacy Noise (sigma = 1.2)
// Sample Box-Muller Gaussian noise: N(0, (sigma * clipNorm)^2 / K)
Random rand = Random();
const double noiseMultiplier = 1.2;
double noiseStd = (noiseMultiplier * clipNorm) / sqrt(1.0); // K=1 client share

List<double> noisedDelta = clippedDelta.map((d) {
  // Box-Muller transform
  double u1 = max(rand.nextDouble(), 1e-7);
  double u2 = rand.nextDouble();
  double z = sqrt(-2.0 * log(u1)) * cos(2.0 * pi * u2);
  return d + z * noiseStd;
}).toList();

// noisedDelta is now ready to upload as 'delta_flat' to /api/mobile/update!
```

---

## 6. End-to-End Verification cURL Script

Before writing mobile frontend code, you can verify the entire 4-step pipeline in terminal right now:

### Step 1: Bootstrap Model
```bash
curl -s https://bsi-engine.onrender.com/api/mobile/bootstrap | head -c 250
```

### Step 2: Upload Test Delta
```bash
curl -X POST https://bsi-engine.onrender.com/api/mobile/update \
  -H "Content-Type: application/json" \
  -d '{
    "device_id": "test_phone_1",
    "region": "Bengaluru",
    "round_id": 1,
    "model_version": 1,
    "n_examples": 100,
    "params_len": 1584,
    "clip_norm": 2.0,
    "noise_multiplier": 1.2,
    "dp_mode": "distributed",
    "delta_flat": '"$(python3 -c 'import json; print(json.dumps([0.001]*1584))')"',
    "eval_examples": 20,
    "eval_accuracy": 0.95
  }'
```

### Step 3: Upload Test Summary
```bash
curl -X POST https://bsi-engine.onrender.com/api/mobile/summary \
  -H "Content-Type: application/json" \
  -d '{
    "device_id": "test_phone_1",
    "region": "Bengaluru",
    "n_transactions": 100,
    "total_spend": 25000.0,
    "total_income": 50000.0,
    "anomaly_count": 1,
    "recurring_monthly": 15000.0,
    "forecast_next_30d": 26000.0,
    "category_totals": {"Food": 5000.0, "Rent": 15000.0, "Misc": 5000.0},
    "hour_histogram": [0,0,0,0,0,0,1,2,5,8,12,15,18,12,8,6,4,5,3,1,0,0,0,0],
    "dow_histogram": [10, 15, 12, 14, 18, 20, 11]
  }'
```

### Step 4: Advance Round & Update Dashboard
```bash
curl -X POST https://bsi-engine.onrender.com/api/mobile/round/advance \
  -H "Content-Type: application/json" \
  -d '{"min_updates": 1}'
```

**Check the result:** Open `https://bsi-engine.onrender.com/` in your browser. The round will now say **Round 2**, and the fleet analytics will reflect your update!

---

## 7. Android SMS Ingestion & Indian Bank Regex Patterns (Dart)

Bank alerts across India (HDFC, SBI, ICICI, Axis, Kotak, Paytm, PhonePe) follow semi-structured templates. Use these verified Dart regex patterns to parse incoming SMS:

```dart
class SmsTransactionParser {
  // 1. Amount: Matches "Rs 450", "INR 1,250.00", "Rs.355.70"
  static final RegExp amountRegex = RegExp(
    r"(?:rs\.?|inr)\s*([0-9][0-9,]*\.?[0-9]{0,2})",
    caseSensitive: false,
  );

  // 2. Transaction Type: Credit vs Debit
  static final RegExp creditRegex = RegExp(
    r"\b(credit|received|credited|refund)\b",
    caseSensitive: false,
  );

  // 3. Payment Channel
  static final RegExp channelRegex = RegExp(
    r"\b(UPI|CARD|NETBANKING|WALLET|CASH|IMPS|DEBIT CARD|CREDIT CARD)\b",
    caseSensitive: false,
  );

  // 4. Merchant / Vendor: captures entity after "to", "at", "for", "paid to", "VPA"
  static final RegExp vendorRegex = RegExp(
    r"(?:to|from|for|at|paid to|vpa)\s+([A-Za-z0-9][A-Za-z0-9 &'.\-]{1,30}?)(?:\s+(?:on|via|\(|txn|[0-9]{2}[-/]|ref|\.))",
    caseSensitive: false,
  );

  static ParsedSms? parse(String smsBody, DateTime receivedTime) {
    final amountMatch = amountRegex.firstMatch(smsBody);
    if (amountMatch == null) return null; // Not a financial SMS

    final rawAmountStr = amountMatch.group(1)!.replaceAll(',', '');
    final double amount = double.tryParse(rawAmountStr) ?? 0.0;
    if (amount <= 0) return null;

    final bool isCredit = creditRegex.hasMatch(smsBody);
    
    // Determine channel
    String channel = "UPI";
    final channelMatch = channelRegex.firstMatch(smsBody);
    if (channelMatch != null) {
      String matched = channelMatch.group(1)!.toUpperCase();
      if (matched.contains("CARD")) channel = "CARD";
      else if (matched.contains("IMPS") || matched.contains("NETBANKING")) channel = "NETBANKING";
      else if (matched.contains("WALLET")) channel = "WALLET";
      else channel = "UPI";
    }

    // Determine vendor
    String vendor = "General Merchant";
    final vendorMatch = vendorRegex.firstMatch(smsBody);
    if (vendorMatch != null) {
      vendor = vendorMatch.group(1)!.trim();
      vendor = vendor.replaceAll(RegExp(r"\s+(A/c|Ref|UPI|Txn).*$", caseSensitive: false), "").trim();
    }

    return ParsedSms(
      amount: amount,
      vendor: vendor.isEmpty ? "Unknown Merchant" : vendor,
      channel: channel,
      isCredit: isCredit,
      timestamp: receivedTime,
      rawSms: smsBody,
    );
  }
}

class ParsedSms {
  final double amount;
  final String vendor;
  final String channel;
  final bool isCredit;
  final DateTime timestamp;
  final String rawSms;

  ParsedSms({
    required this.amount,
    required this.vendor,
    required this.channel,
    required this.isCredit,
    required this.timestamp,
    required this.rawSms,
  });
}
```

---

## 8. Data Requirements & The "Missing Field" (Category Label)

### What SMS Provides:
* ✅ Amount
* ✅ Merchant / Entity Name
* ✅ Channel (`UPI`, `CARD`, `NETBANKING`, etc.)
* ✅ Date & Timestamp
* ✅ Debit vs. Credit Flag

### What SMS Does NOT Provide:
* ❌ **Ground-Truth Category Label** (`Food`, `Groceries`, `Rent`, `Utilities`, etc.).
  - A bank SMS says *"Debited Rs 450 to Swiggy"*, but the bank never specifies the category `"Food"`.

### How to Handle This in the Mobile App:
1. **For Inference (Real-Time Prediction):**
   - The on-device Softmax classifier uses the 143-D feature contract and automatically **predicts** the category (e.g. Swiggy $\to$ `Food` with 98% confidence).
2. **For Training (Supervised Mini-Batch SGD):**
   - To compute gradients on the phone, the training loop requires ground-truth target indices $y \in \{0, \dots, 10\}$.
   - **Method A (User Confirmation in UI):** The app shows the parsed SMS with the predicted category badge. The user taps "Confirm" (or chooses another category from a dropdown if incorrect). Once confirmed, it is marked as a verified labeled training sample!
   - **Method B (Pre-Loaded Demo Seed Data):** During a college viva evaluation, you cannot wait for 50 real bank SMS alerts to arrive on stage. The app should have a **"Load Demo Seed Data"** button that seeds 25–50 realistic pre-labeled transactions into the local SQLite database.

### Ready-to-Use Demo Seed Data (Bundle inside app `assets/seed_expenses.json`):
```json
[
  {"vendor": "Swiggy", "amount": 349.00, "channel": "UPI", "category": "Food", "is_credit": false},
  {"vendor": "Zomato", "amount": 520.00, "channel": "UPI", "category": "Food", "is_credit": false},
  {"vendor": "Zepto", "amount": 680.00, "channel": "UPI", "category": "Groceries", "is_credit": false},
  {"vendor": "D-Mart", "amount": 2450.00, "channel": "CARD", "category": "Groceries", "is_credit": false},
  {"vendor": "Uber India", "amount": 280.00, "channel": "UPI", "category": "Transport", "is_credit": false},
  {"vendor": "BESCOM Electricity", "amount": 1850.00, "channel": "NETBANKING", "category": "Utilities", "is_credit": false},
  {"vendor": "House Rent", "amount": 18000.00, "channel": "NETBANKING", "category": "Rent", "is_credit": false},
  {"vendor": "Apollo Pharmacy", "amount": 890.00, "channel": "CARD", "category": "Health", "is_credit": false},
  {"vendor": "Netflix India", "amount": 649.00, "channel": "CARD", "category": "Entertainment", "is_credit": false},
  {"vendor": "Salary Payroll", "amount": 65000.00, "channel": "NETBANKING", "category": "Income", "is_credit": true}
]
```

---

## 9. Mobile UI Elements & Screen Wireframes for a Winning Viva Demo

To make the demonstration comprehensive and understandable to examiners, the mobile app should visually present each step of the pipeline across 4 clean tabs or cards:

### Screen 1: Real-Time Ingestion & On-Device Softmax Inference
```text
┌────────────────────────────────────────────────────────┐
│  BSI Edge Wallet                 ● Model v1 (Sync)     │
├────────────────────────────────────────────────────────┤
│ [ Button: Simulate Incoming SMS ] [ Button: Scan SMS ] │
│                                                        │
│ LATEST PARSED SMS:                                     │
│ ┌────────────────────────────────────────────────────┐ │
│ │ "Rs 450 debited via UPI to Swiggy on 11-Oct-26"    │ │
│ │ Amount: ₹450.00   | Channel: UPI   | Debit         │ │
│ │ Merchant: SWIGGY  | Time: 14:32    | Status: Local │ │
│ └────────────────────────────────────────────────────┘ │
│                                                        │
│ ON-DEVICE INFERENCE ENGINE:                            │
│ ┌────────────────────────────────────────────────────┐ │
│ │ Predicted: FOOD & DINING  (Confidence: 98.4%)      │ │
│ │ Latency: 8 microseconds (0.008 ms) Pure Dart       │ │
│ │ [ Confirm Category ]  [ Dropdown: Change Category ]│ │
│ └────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────┘
```

### Screen 2: Anomaly Detection & Budget Forecasting
```text
┌────────────────────────────────────────────────────────┐
│  Edge Analytics & Safeguards                           │
├────────────────────────────────────────────────────────┤
│ ANOMALY DETECTION ENGINE (MAD Z-SCORE):                │
│ ┌────────────────────────────────────────────────────┐ │
│ │ ⚠ HIGH-SPEND ANOMALY FLAGGED!                     │ │
│ │ Merchant: BESCOM Electricity Bill                  │ │
│ │ Amount: ₹8,420 (Normal Median: ₹1,850)             │ │
│ │ MAD Z-Score: 3.42 > 3.0 threshold (AUC = 0.9901)   │ │
│ └────────────────────────────────────────────────────┘ │
│                                                        │
│ 30-DAY DECOMPOSED HOLT FORECAST:                       │
│ ┌────────────────────────────────────────────────────┐ │
│ │ Monthly Commitments : ₹22,000 (Rent + Bills)       │ │
│ │ Daily Discretionary : ₹1,120 / day                 │ │
│ │ 30-Day Total Est.   : ₹55,600 (MAPE: 13.2%)        │ │
│ └────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────┘
```

### Screen 3: On-Device Federated Training (The Core Viva Screen)
```text
┌────────────────────────────────────────────────────────┐
│  Federated Local Trainer                               │
├────────────────────────────────────────────────────────┤
│ Local Dataset: 48 Verified Transactions                │
│ Base Model: Round 1 Weights (1,584 parameters)         │
│                                                        │
│ [ BUTTON: START ON-DEVICE TRAINING ]                   │
│                                                        │
│ TRAINING PROGRESS:                                     │
│ [████████████████████████████████████] 12 / 12 Epochs  │
│ Local Cross-Entropy Loss : 0.421 -> 0.084              │
│ Local Validation Accuracy: 93.75%                      │
│                                                        │
│ PRIVACY FIREWALL ENFORCEMENT:                          │
│  [✓] L2 Sensitivity Norm Clipped (||Δw|| <= 2.0)       │
│  [✓] Gaussian DP Noise Added (sigma = 1.2)             │
│  [✓] Zero-Sum Mask Applied (SecAgg+)                   │
│  [✓] Transmitted Package: Exactly 1,584 Floats         │
└────────────────────────────────────────────────────────┘
```

### Screen 4: Cloud Sync & Render Dashboard Trigger
```text
┌────────────────────────────────────────────────────────┐
│  Cloud Synchronization (Render)                        │
├────────────────────────────────────────────────────────┤
│ Cloud URL: https://bsi-engine.onrender.com             │
│ Server Status: Online (HTTP 200)                       │
│                                                        │
│ 1. [ BUTTON: UPLOAD PARAMETER DELTA ]                  │
│    Status: Delta accepted by server (Pending: 1)       │
│                                                        │
│ 2. [ BUTTON: UPLOAD PRIVACY-SAFE SUMMARY ]             │
│    Status: Spend histograms synced (Zero PII)          │
│                                                        │
│ 3. [ BUTTON: TRIGGER ROUND ADVANCE (FEDAVG) ]          │
│    Result: Round 1 -> Round 2 Advanced!                │
│    Global Fleet Accuracy updated to 91.72%             │
│                                                        │
│ ┌────────────────────────────────────────────────────┐ │
│ │  >>> VIEW LIVE WEB DASHBOARD ON RENDER <<<         │ │
│ │  (Opens https://bsi-engine.onrender.com)           │ │
│ └────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────┘
```
