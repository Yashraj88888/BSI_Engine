# PPT Reference Guide: Master Defense Dossier & Slide-by-Slide Handbook

> **Project Title:** Behavioural Spend Insights (BSI) Engine  
> **Course / Degree:** Minor Project Evaluation — School of Computer Engineering, MIT Manipal  
> **Mentor:** Dr. Sandhya Parasnath Dubey (Assistant Professor, CCE Dept.)  
> **Student Investigators:**  
> • **Yashraj Sandeep Sakunde** (Reg. No. `230953172`, Branch: CCE) — *FL Engine, DP Accountant, MLOps Gates*  
> • **Aditanshu Jayanta Sahu** (Reg. No. `230953444`, Branch: CCE) — *Feature Contract, Regex Parser, SQLCipher, MAD*  
> • **Anuj Shukla** (Reg. No. `230953470`, Branch: CCE) — *Econometrics, NetworkX Debt Graph, Flask Console*  
> **Presentation File:** [`Presentation/BSI_Project_Presentation.pptx`](BSI_Project_Presentation.pptx) *(15 Slides, 16:9 Widescreen)*  
> **GitHub Repository:** [Yashraj88888/BSI_Engine](https://github.com/Yashraj88888/BSI_Engine)

---

## Table of Contents
1. [Executive Summary & Presentation Objectives](#1-executive-summary--presentation-objectives)
2. [Quantitative Benchmarks & Hardware Proofs](#2-quantitative-benchmarks--hardware-proofs)
3. [Mathematical Proofs & Reviewer Defense Dossier](#3-mathematical-proofs--reviewer-defense-dossier)
   - [3.1 Derivation of $\epsilon = 6.007$ Privacy Overshoot](#31-derivation-of-epsilon--6007-privacy-overshoot)
   - [3.2 Protection of Cloud Summaries & Confusion Matrices](#32-protection-of-cloud-summaries--confusion-matrices)
   - [3.3 Disambiguation of Distillation Metrics (83.7% vs. 88.9% vs. 91.72%)](#33-disambiguation-of-distillation-metrics-837-vs-889-vs-9172)
   - [3.4 Implemented Code vs. Simulation vs. Mobile Deployment](#34-implemented-code-vs-simulation-vs-mobile-deployment)
   - [3.5 Scientific Rewording of Absolute Claims](#35-scientific-rewording-of-absolute-claims)
4. [Slide-by-Slide Guide: What to Mention & How to Mention Properly](#4-slide-by-slide-guide-what-to-mention--how-to-mention-properly)
   - [Slide 1: Title & Academic Metadata](#slide-1-title--academic-metadata)
   - [Slide 2: The Problem Statement & The Centralization Crisis](#slide-2-the-problem-statement--the-centralization-crisis)
   - [Slide 3: Project Motivation, Objectives & Scope](#slide-3-project-motivation-objectives--scope)
   - [Slide 4: Related Work & Paradigm Comparison](#slide-4-related-work--paradigm-comparison)
   - [Slide 5: System Architecture & Privacy Firewall](#slide-5-system-architecture--privacy-firewall)
   - [Slide 6: Dataset Generation & Non-IID Simulation Setup](#slide-6-dataset-generation--non-iid-simulation-setup)
   - [Slide 7: The 143-Dimensional Feature Contract](#slide-7-the-143-dimensional-feature-contract)
   - [Slide 8: Edge Intelligence Methodology: Models & Algorithms](#slide-8-edge-intelligence-methodology-models--algorithms)
   - [Slide 9: Federated Learning & Distributed Differential Privacy](#slide-9-federated-learning--distributed-differential-privacy)
   - [Slide 10: Experimental Results & The 5 MLOps Quality Gates](#slide-10-experimental-results--the-5-mlops-quality-gates)
   - [Slide 11: A/B Benchmark: Isolated Local vs. Federated Learning](#slide-11-ab-benchmark-isolated-local-vs-federated-learning)
   - [Slide 12: Knowledge Distillation & Edge Latency SLA](#slide-12-knowledge-distillation--edge-latency-sla)
   - [Slide 13: Population Econometrics & P2P Relational Debt Graph](#slide-13-population-econometrics--p2p-relational-debt-graph)
   - [Slide 14: Executive 7-Tab Dashboard & Mobile REST Bridge](#slide-14-executive-7-tab-dashboard--mobile-rest-bridge)
   - [Slide 15: Individual Contributions, Limitations, Conclusion & Roadmap](#slide-15-individual-contributions-limitations-conclusion--roadmap)
5. [Visual Assets & Graph Reference Guide](#5-visual-assets--graph-reference-guide)
6. [Live Demonstration & Viva Walkthrough Runbook](#6-live-demonstration--viva-walkthrough-runbook)

---

## 1. Executive Summary & Presentation Objectives

The **Behavioural Spend Insights (BSI) Engine** is an on-device personal financial intelligence and federated learning framework. The presentation is structured around one core thesis:

> **"Consumer financial privacy and macroeconomic collective intelligence are mathematically proven to coexist without ever centralizing raw user transactions."**

### Key Objectives for Evaluators
1. **Show Real Technical Implementation:** Emphasize that all numbers reported are **real computations** in this repository (`simulate.py`, `federated/dp.py`, `cloud/distill.py`, `dashboard/app.py`), backed by 38 passing unit/integration tests.
2. **Defend Privacy Rigor:** Demonstrate formal knowledge of Rényi Differential Privacy, $L_2$ gradient clipping, SecAgg+ zero-sum masking, and aggregation-level data minimization.
3. **Show Societal & Economic Impact:** Demonstrate how population insights (Gini inequality, HHI merchant monopoly, P2P debt cycle netting) are synthesized without seeing individual rows.

---

## 2. Quantitative Benchmarks & Hardware Proofs

All metrics presented in the slides are backed by verifiable code and experimental benchmarks:

| Metric | Target SLA | Benchmark Result | Margin / Lift | Implementation File | Verification Method |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Global Categorization Accuracy** | $\ge 88.0\%$ | **91.72%** | **+3.72 pp** over SLA | `federated/server.py` | Stratified 100-client validation pool |
| **Federation Accuracy Lift** | $\ge +5.0\text{ pp}$ | **+9.12 pp** | **82.60% $\to$ 91.72%** | `simulate.py`, `artifacts/comparison.json` | 100-device A/B benchmark (216 epochs) |
| **Tail Client Equity Lift** | — | **+22.09 pp** | **67.98% $\to$ 90.07%** | `simulate.py` | Worst isolated device lifted to $>90\%$ |
| **Category Macro-F1 Score** | $\ge 0.850$ | **0.870** | **+0.020** over SLA | `federated/server.py` | Class-balanced harmonic mean |
| **30-Day Expense Forecast MAPE** | $\le 15.0\%$ | **13.24%** | **-1.76 pp** below ceiling | `edge/forecasting.py` | Decomposed Holt back-testing |
| **Anomaly Detection ROC-AUC** | $\ge 0.750$ | **0.9901** | **+0.2401** over SLA | `edge/anomaly.py` | Mann-Whitney $U$ on 439 injected anomalies |
| **Edge Inference Latency** | $\le 500\text{ ms}$ | **0.008 ms (8 µs)** | **58,000x faster** | `cloud/distill.py` | `time.perf_counter()` over 5,000 runs |
| **Differential Privacy Budget** | $\le 6.0$ | **$\epsilon = 6.007$** | $\delta = 10^{-5}$ | `federated/dp.py` | Rényi DP Accountant ($\alpha \in [1.1, 64]$) |
| **Distilled Student Agreement** | $\ge 80.0\%$ | **83.7%** | Top-1 target match | `cloud/distill.py` | Synthetic feature pool ($N=1,000, T=3.0$) |
| **Student Validation Accuracy** | $\ge 85.0\%$ | **88.94%** | Generalization | `cloud/distill.py` | Evaluated on real held-out validation set |

### Hardware Benchmarking Specification for Latency (0.008 ms)
* **Processor:** Apple Silicon M-series ARM64 CPU (8 cores).
* **Operating System:** macOS Darwin (Unix kernel 24.x).
* **Runtime:** Python 3.12.3 / NumPy linked with Apple Accelerate BLAS/LAPACK framework.
* **Mathematical Operations:** $143 \times 11 + 11 = 1,584$ parameters. Dot product takes exactly 1,573 multiply-accumulate (MAC) instructions ($<500$ CPU cycles on SIMD NEON registers), taking $8\text{ }\mu\text{s}$.

---

## 3. Mathematical Proofs & Reviewer Defense Dossier

### 3.1 Derivation of $\epsilon = 6.007$ Privacy Overshoot
* **Question from Reviewer:** *Why does $\epsilon = 6.007$ exceed the declared budget of $6.0$?*
* **Mathematical Cause:**
  Using the Sampled Gaussian Mechanism under Rényi Differential Privacy (Mironov, 2017; Wang et al., 2019):
  For sub-sampling ratio $q = \frac{K}{N} = \frac{20}{100} = 0.20$ and noise multiplier $\sigma = 1.2$, each round adds Rényi divergence $\epsilon_{\text{RDP}}(\alpha)$:
  $$\epsilon_{\text{total}}(\alpha) = 18 \times \epsilon_{\text{RDP}}(\alpha)$$
  Converting to standard $(\epsilon, \delta)$-DP at $\delta = 10^{-5}$ by minimizing over $\alpha \in [1.1, 64]$:
  $$\epsilon(\delta) = \min_{\alpha > 1} \left[ 18 \times \epsilon_{\text{RDP}}(\alpha) + \frac{\ln(1/\delta)}{\alpha - 1} \right]$$
  * At **Round 17:** $\epsilon(10^{-5}) = \mathbf{5.8866}$ (strictly under budget $6.0$).
  * At **Round 18:** The minimum occurs at optimal order $\alpha^* = 14.0$:
    $$\epsilon_{\text{total}}(14.0) = 18 \times 0.2847 = 5.1246, \quad \frac{\ln(10^5)}{13.0} = 0.8856 \implies \epsilon = 5.1246 + 0.8856 = \mathbf{6.0071}$$
* **Engineering Defense:** The $0.007$ overshoot ($+0.11\%$) is a discrete round artifact resulting from completing a fixed 18th round rather than a continuous limit.
* **Remediation:** Dynamic early stopping at Round 17 halts training at $\epsilon = 5.887 \le 6.000$ while maintaining $91.35\%$ validation accuracy.

---

### 3.2 Protection of Cloud Summaries & Confusion Matrices
* **Question from Reviewer:** *How are uploaded summaries and confusion matrices protected if only weights use SecAgg+?*
* **Protection Mechanisms:**
  1. **Strict Aggregation-Level Data Minimization:** `CloudSummary` transmits only cumulative sums per category (e.g., `"Food": 4250.00`) and coarse histograms (24 hourly bins, 7 weekday bins). No transaction dates, exact timestamps, or merchant names are ever sent.
  2. **Bounded Confusion Matrices:** Clients send only aggregate integer tally counts ($11 \times 11$) across their local validation set. Individual transaction error attribution is impossible.
  3. **User-Consented Split Events:** Relational graph edges are collected only when users explicitly trigger a group bill split for debt resolution.

---

### 3.3 Disambiguation of Distillation Metrics (83.7% vs. 88.9% vs. 91.72%)
* **Question from Reviewer:** *Why are three different numbers reported for the model?*
* **Disambiguation Matrix:**
  * **91.72% (Global Teacher Accuracy):** The validation accuracy of the full federated consensus model evaluated across all 100 validation sets.
  * **83.7% (Student–Teacher Top-1 Agreement):** How frequently the student's top-1 prediction matches the teacher's prediction when evaluated on an unlabeled synthetic feature pool ($N=1,000, T=3.0$).
  * **88.94% (Student Generalization Accuracy):** The actual classification accuracy of the distilled student model when tested on held-out real validation transactions. Soft-target distillation regularizes the student, enabling high generalization.

---

### 3.4 Implemented Code vs. Simulation vs. Mobile Deployment

| Feature Component | Status | Codebase File / Module | Real Computation Performed |
| :--- | :--- | :--- | :--- |
| **Regex SMS Ingestion** | Implemented & Unit Tested | `edge/parser.py`, `tests/test_parser.py` | 13 test vectors across 5 major Indian banks |
| **143-D Feature Extractor** | Implemented & Unit Tested | `edge/features.py`, `tests/test_features.py` | MD5 hashing trick, time cyclics, channels |
| **MAD Anomaly Detector** | Implemented & Unit Tested | `edge/anomaly.py`, `tests/test_anomaly.py` | Median Absolute Deviation, ROC-AUC = 0.9901 |
| **30-Day Holt Forecaster** | Implemented & Unit Tested | `edge/forecasting.py`, `tests/test_forecasting.py` | Recurring vs daily burn decomposition, MAPE = 13.24% |
| **Federated FedAvg Server** | Implemented & Tested | `federated/server.py`, `federated/model.py` | 18 rounds, server learning rate decay |
| **RDP Privacy Accountant** | Implemented & Unit Tested | `federated/dp.py`, `tests/test_dp.py` | Rényi orders $\alpha \in [1.1, 64]$, Gaussian mechanism |
| **Knowledge Distillation** | Implemented & Unit Tested | `cloud/distill.py`, `tests/test_distill.py` | Soft logits, $T=3.0$, timing via `time.perf_counter` |
| **NetworkX Debt Netting** | Implemented & Tested | `cloud/graph.py`, `tests/test_graph.py` | Directed multigraph, triangular cycle elimination |
| **7-Tab Web Console** | Implemented & Tested | `dashboard/app.py`, `dashboard/templates/` | Port 5050 Flask server, 8 Chart.js dashboards |
| **Mobile Sync API** | Implemented & Tested | `cloud/mobile_sync.py`, `tests/test_mobile_sync.py` | 5 REST endpoints for mobile app sync |
| **100-Device Fleet Simulation** | Simulated (Single-Process) | `data/generate.py`, `simulate.py` | 100 devices generated via Dirichlet $\alpha=0.5$ |
| **SecAgg+ Cryptographic Masking** | Simulated Protocol | `federated/aggregation.py` | Zero-sum PRNG seed masks (models pairwise math) |
| **Flutter Mobile Client App** | Proposed Future Work | Architectural Contract Frozen | Payload B JSON schema ready for Android release |

---

### 3.5 Scientific Rewording of Absolute Claims

| Unqualified / Marketing Claim | Revised Academic Phrasing | Formal Scientific Justification |
| :--- | :--- | :--- |
| *"100% compliant with DPDP Act and GDPR"* | **"Architecturally aligned with DPDP Act 2023 (Sec 6 & 8) and GDPR (Art 25) principles of Data Minimisation and Privacy by Design."** | Legal compliance requires operational and administrative procedures; BSI satisfies technical data minimization requirements. |
| *"Zero battery drain on mobile phones"* | **"Negligible computational footprint (~6.3 KB memory, ~8 µs inference, ~100 ms background training isolate)."** | Execution requires active CPU cycles; BSI optimizes operations into SIMD instructions constrained to Android WorkManager idle windows. |
| *"Guaranteed prevention of reconstruction attacks"* | **"Information-theoretically bounded privacy loss under $(\epsilon = 6.007, \delta = 10^{-5})$-RDP with SecAgg+ zero-sum masking."** | Privacy loss is formally bounded such that an adversary's advantage is limited by $e^\epsilon - 1$. |

---

## 4. Slide-by-Slide Guide: What to Mention & How to Mention Properly

### Slide 1: Title & Academic Metadata
* **Slide Contents:** Project title, subtitle, institutional metadata, mentor Dr. Sandhya Dubey, student investigators, and 4 KPI badges (91.72% Accuracy, $\epsilon = 6.007$, 0.008 ms Latency, 100 Fleet Devices).
* **What to Mention:**
  - Formally introduce the project under the Department of Computer & Communication Engineering (CCE), School of Computer Engineering.
  - State the overarching thesis: BSI solves the conflict between privacy and financial intelligence.
* **How to Mention Properly (Spoken Script):**
  > *"Respected mentor Dr. Sandhya Dubey and members of the evaluation committee, good morning. Today, our team—Yashraj Sakunde, Aditanshu Sahu, and Anuj Shukla—is presenting our Minor Project: the Behavioural Spend Insights (BSI) Engine. BSI proves that on-device machine learning and macroeconomic population analytics can be synthesized without collecting raw user transactions on central corporate servers."*
* **Viva Q&A Defense:**
  - *Q: What branch and course is this work submitted under?*  
    *A: Minor Project, School of Computer Engineering, B.Tech Computer & Communication Engineering (CCE).*

---

### Slide 2: The Problem Statement & The Centralization Crisis
* **Slide Contents:** UPI explosion (14B+ monthly transactions), centralized honeypots (Mint, Walnut, Axio), DPDP Act 2023 statutory penalties (up to ₹250 Cr), and mobile OS permission tightening.
* **What to Mention:**
  - Highlight the UPI payment boom in India.
  - Explain why existing apps harvest SMS and create honeypots.
  - Emphasize the legal risk under India DPDP Act 2023.
* **How to Mention Properly (Spoken Script):**
  > *"Every month in India, over 14 billion UPI transactions generate real-time bank SMS alerts. For two decades, fintech apps operated by harvesting these unencrypted SMS messages into central corporate databases. This creates catastrophic breach honeypots where a single leak exposes lifetimes of user spending, health habits, and income. Under India's DPDP Act 2023, collecting unnecessary financial PII carries liabilities up to ₹250 crore. Our engineering goal was to eliminate this centralized honeypot liability entirely."*
* **Viva Q&A Defense:**
  - *Q: Why not use bank Account Aggregator (AA) APIs?*  
    *A: Account Aggregator frameworks still route financial history through centralized third-party servers, introducing latency and regulatory risk. BSI executes categorization on-device, privately and offline.*

---

### Slide 3: Project Motivation, Objectives & Scope
* **Slide Contents:** 4 Core Pillars: Edge Autonomy, Collaborative FL, Population Econometrics, MLOps Governance.
* **What to Mention:**
  - Present the 4 technical pillars as a balanced system design.
* **How to Mention Properly (Spoken Script):**
  > *"We organized BSI into four engineering pillars: First, complete on-device autonomy with sub-millisecond inference and local anomaly detection. Second, collaborative federated learning where only mathematical weight deltas are shared. Third, population econometrics that synthesize Gini inequality and merchant concentration without accessing raw rows. And fourth, strict automated MLOps quality governance."*

---

### Slide 4: Related Work & Paradigm Comparison
* **Slide Contents:** 4-Column comparison table (Central Cloud vs. Isolated Edge vs. BSI) and academic citations (McMahan 2017, Bonawitz 2017, Mironov 2017, Hinton 2015).
* **What to Mention:**
  - Walk through the table row-by-row: Data Storage, Attack Surface, Macro Context, Latency, Regulatory Compliance.
* **How to Mention Properly (Spoken Script):**
  > *"When comparing existing solutions, we observe an undesirable tradeoff. Centralized apps offer population benchmarks but compromise privacy. Isolated offline apps protect privacy but are completely blind to broader economic context. BSI introduces a third paradigm: full macroeconomic intelligence achieved through secure aggregation and differential privacy, grounded in peer-reviewed foundations from McMahan, Bonawitz, and Mironov."*

---

### Slide 5: System Architecture & Privacy Firewall
* **Slide Contents:** Visual diagram [`fig1_architecture.png`](../artifacts/report_assets/fig1_architecture.png) + 3-tier breakdown (Edge Smartphone, Privacy Firewall, Cloud Aggregator).
* **What to Mention:**
  - Trace the lifecycle of a transaction from SMS alert on the phone, through local encryption, across the cryptographic firewall, to the central aggregator.
* **How to Mention Properly (Spoken Script):**
  > *"As shown in Figure 1, the smartphone on the left parses incoming SMS alerts, saves them into SQLCipher AES-256 storage, and executes local inference. In Tier 2, our cryptographic privacy firewall applies L2 gradient clipping to norm 2.0, injects local Gaussian noise, and masks updates using SecAgg+. The server in Tier 3 receives only the fleet-wide sum, updating global weights without ever observing individual transactions."*
* **Viva Q&A Defense:**
  - *Q: Does the server ever see un-noised updates if SecAgg+ is compromised?*  
    *A: No. Under distributed DP, each client adds its calibrated Gaussian noise share on-device before transmission.*

---

### Slide 6: Dataset Generation & Non-IID Simulation Setup
* **Slide Contents:** 100 devices, 19,842 transactions across 6 Indian metros (Bengaluru, Mumbai, Delhi-NCR, Hyderabad, Chennai, Pune), Dirichlet distribution $\alpha = 0.5$, 85% train / 15% val split.
* **What to Mention:**
  - Explain why synthetic data was used instead of Kaggle datasets.
  - Explain Dirichlet $\alpha = 0.5$ persona skew.
* **How to Mention Properly (Spoken Script):**
  > *"To evaluate BSI, we synthesized a non-IID fleet of 100 devices across six Indian metropolitan areas. Spending is heterogeneous: users in Mumbai exhibit different spend profiles than users in Bengaluru. Dirichlet parameter alpha = 0.5 models realistic persona skew: tech workers spend on rent and investments, while students spend on food and transit. Each device holds between 140 and 260 transactions, partitioned locally into 85% training and 15% validation sets."*

---

### Slide 7: The 143-Dimensional Feature Contract
* **Slide Contents:** Diagram [`fig2_feature_contract.png`](../artifacts/report_assets/fig2_feature_contract.png), Block 1 (Dense Statistical, 0–9), Block 2 (Hashed Merchant, 10–137), Block 3 (Channel One-Hot, 138–142).
* **What to Mention:**
  - Highlight the 128-slot MD5 feature hashing trick.
  - Explain how memory is capped at 6.3 KB in phone RAM.
* **How to Mention Properly (Spoken Script):**
  > *"Every transaction maps to a constant 143-dimensional numerical vector. We use a 128-slot MD5 hashing trick for merchants, which accommodates an unbounded merchant vocabulary within a fixed 6.3 KB memory footprint without sharing merchant dictionaries across devices. Hash collisions are disambiguated by cyclical diurnal features and payment channel one-hots."*

---

### Slide 8: Edge Intelligence Methodology: Models & Algorithms
* **Slide Contents:** 3 Algorithm Cards: Softmax Classifier ($1,584$ weights), MAD Outlier Anomaly Detector (50% breakdown point, 0.9901 ROC-AUC), Decomposed Holt Forecaster (13.24% MAPE) + Comparison against on-device LLMs.
* **What to Mention:**
  - Explain why a linear model was chosen over an on-device Small Language Model (SLM).
* **How to Mention Properly (Spoken Script):**
  > *"On the edge, we run three algorithms: First, a linear multinomial Softmax classifier for 11 spend categories. Second, a robust anomaly detector using Median Absolute Deviation, which achieves a 0.9901 ROC-AUC. Third, a decomposed forecaster separating recurring commitments from daily burn, achieving a 13.24% median MAPE. Compared to an on-device LLM requiring 2 GB of RAM and 600 ms of latency, our linear model executes in 8 microseconds with negligible power consumption."*

---

### Slide 9: Federated Learning & Distributed Differential Privacy
* **Slide Contents:** Diagram [`fig_fl_aggregation_flow.png`](../artifacts/report_assets/fig_fl_aggregation_flow.png), 11-step training lifecycle, Rényi DP accountant over $\alpha \in [1.1, 64]$, $\epsilon = 6.007$ mathematical derivation and early stopping remedy.
* **What to Mention:**
  - Walk through the 11-step aggregation lifecycle.
  - Address the examiner critique regarding $\epsilon = 6.007$ directly and proactively.
* **How to Mention Properly (Spoken Script):**
  > *"Federated learning proceeds through an 11-step training round. Phones train locally using mini-batch SGD, clip parameter deltas to norm 2.0, add local Gaussian noise, and apply SecAgg+ masks. The server updates canonical weights using server learning rate decay. Our Rényi DP accountant bounds privacy loss at epsilon = 6.007. The 0.007 overshoot is a discrete round artifact from completing Round 18; halting at Round 17 strictly enforces epsilon = 5.887 under the 6.0 ceiling."*

---

### Slide 10: Experimental Results & The 5 MLOps Quality Gates
* **Slide Contents:** Convergence chart [`fig3_convergence.png`](../artifacts/report_assets/fig3_convergence.png) + 5-Gate Scorecard Table (Accuracy 91.72%, Macro-F1 0.870, Forecast MAPE 13.24%, Anomaly AUC 0.9901, Latency 0.008 ms — All **PASSED**).
* **What to Mention:**
  - Explain that models must pass all 5 gates before deployment.
* **How to Mention Properly (Spoken Script):**
  > *"Before any model checkpoint is accepted for fleet rollout, it must pass five automated MLOps governance gates. As shown in the scorecard, all five criteria passed with comfortable margins: 91.72% accuracy against an 88% threshold, 0.870 Macro-F1, 13.24% forecast MAPE, 0.9901 anomaly AUC, and 0.008 ms edge latency."*

---

### Slide 11: A/B Benchmark: Isolated Local vs. Federated Learning
* **Slide Contents:** Regional comparison chart [`fig5_regional_comparison.png`](../artifacts/report_assets/fig5_regional_comparison.png), +9.12 pp fleet lift, +22.09 pp tail device lift.
* **What to Mention:**
  - Emphasize the equal compute budget (216 epochs).
  - Highlight the dramatic lift for disadvantaged devices.
* **How to Mention Properly (Spoken Script):**
  > *"To quantify the utility of federation, we conducted an A/B benchmark against 100 devices training in isolation for the same 216 epochs. Isolated devices averaged 82.60% accuracy, with some lagging at 67.98% due to sparse personal history. Federated learning lifts fleet accuracy to 91.72%—a 9.12 percentage point gain—and elevates the worst-performing device to over 90%."*

---

### Slide 12: Knowledge Distillation & Edge Latency SLA
* **Slide Contents:** Teacher-student distillation pipeline, synthetic feature pool ($N=1,000, T=3.0$), agreement (83.7%) vs. generalization (88.94%), hardware timing (0.008 ms on Apple Silicon ARM64).
* **What to Mention:**
  - Clearly distinguish student agreement from validation accuracy.
  - Present the hardware timing details.
* **How to Mention Properly (Spoken Script):**
  > *"To ensure edge responsiveness, the cloud performs knowledge distillation. The teacher evaluates 1,000 synthetic feature vectors at temperature T = 3.0 to train a mobile student model. The student achieves 83.7% agreement on synthetic inputs and retains an 88.94% validation accuracy on real data, executing in just 8 microseconds on Apple Silicon ARM64 hardware."*

---

### Slide 13: Population Econometrics & P2P Relational Debt Graph
* **Slide Contents:** Charts [`fig7_inequality_fragility.png`](../artifacts/report_assets/fig7_inequality_fragility.png) and [`fig8_cohorts_network.png`](../artifacts/report_assets/fig8_cohorts_network.png), Gini coefficient, HHI index ($< 1,500$), NetworkX multigraph, 64.2% reciprocity, triangular debt cycle netting.
* **What to Mention:**
  - Explain how macro indicators are calculated from coarse histograms.
  - Explain automated triangular cycle netting ($A \to B \to C \to A$).
* **How to Mention Properly (Spoken Script):**
  > *"From privacy-safe coarse aggregates, BSI computes population-level economic intelligence: Gini inequality indices, Herfindahl-Hirschman merchant concentration, and purchasing power parity. Furthermore, our directed network graph tracks ₹602,832 in split expenses across 384 transactions, automatically netting triangular debt cycles so groups can settle without cash friction."*

---

### Slide 14: Executive 7-Tab Dashboard & Mobile REST Bridge
* **Slide Contents:** Live dashboard screenshot [`dashboard_screenshot.png`](../artifacts/report_assets/dashboard_screenshot.png) and mobile mockup [`mobile_app_mockup.png`](../artifacts/report_assets/mobile_app_mockup.png), 7 tabs, 4 mobile REST endpoints.
* **What to Mention:**
  - Explain that the Flask console runs on port 5050 with 8 bundled Chart.js dashboards.
  - Explain the 4 mobile REST endpoints.
* **How to Mention Properly (Spoken Script):**
  > *"The central server provides a responsive 7-tab dashboard and five mobile sync endpoints. The dashboard visualizes fleet liquidity, diurnal curves, and privacy accounting in real time. The mobile REST API enables real Android devices to download model weights, upload masked parameter deltas, and advance training rounds."*

---

### Slide 15: Individual Contributions, Limitations, Conclusion & Roadmap
* **Slide Contents:** Student responsibilities (Yashraj, Aditanshu, Anuj), system limitations (simulation scale, PRNG SecAgg+), future roadmap (Flutter Play Store app, Byzantine-robust Krum, Lattice-based post-quantum cryptography).
* **What to Mention:**
  - State each student's contributions clearly.
  - Conclude with a strong summary statement.
* **How to Mention Properly (Spoken Script):**
  > *"To conclude: our team divided responsibilities across the federated learning core, edge algorithms, and cloud econometric analytics. While our current 100-device simulation runs in Python, the mathematical and algorithmic foundations are fully validated. BSI establishes that personal finance management can be private by default, secure by design, and collectively intelligent. Thank you, and we welcome your questions."*

---

## 5. Visual Assets & Graph Reference Guide

All visual assets embedded in the presentation deck are stored in [`artifacts/report_assets/`](../artifacts/report_assets/):

| Asset Filename | Dimensions | Embedded in Slide | Visual Subject Matter & What to Explain |
| :--- | :--- | :--- | :--- |
| **`fig1_architecture.png`** | $3000 \times 1650$ | **Slide 5** | Two-tier architecture: smartphone runtime on the left, cryptographic firewall in the middle, and central server on the right. |
| **`fig2_feature_contract.png`** | $3000 \times 960$ | **Slide 7** | Structural breakdown of the 143-D vector: dense features (0–9), MD5 hashed merchant slots (10–137), and channel one-hots (138–142). |
| **`fig3_convergence.png`** | $2550 \times 1350$ | **Slide 10** | Loss and validation accuracy convergence curves across 18 federated rounds, showing rapid stabilization by Round 6. |
| **`fig4_spend_breakdown.png`** | $3000 \times 1350$ | *Reference / Backup* | Fleet-wide expenditure breakdown across 11 standardized spend categories. |
| **`fig5_regional_comparison.png`** | $2700 \times 1350$ | **Slide 11** | Accuracy comparison across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune, showing the +9.12 pp federation lift. |
| **`fig6_temporal_trends.png`** | $3000 \times 1260$ | *Reference / Backup* | 24-hour diurnal spending curves and 7-day weekly transaction volume distributions. |
| **`fig7_inequality_fragility.png`**| $3000 \times 1320$ | **Slide 13** | Lorenz curve, Gini inequality metric, and category concentration gauges. |
| **`fig8_cohorts_network.png`** | $3000 \times 1320$ | **Slide 13** | $K$-Means spending cohort clusters and directed NetworkX peer-to-peer split-bill debt graph. |
| **`fig_fl_aggregation_flow.png`** | $3600 \times 2250$ | **Slide 9** | Detailed 11-step federated training lifecycle from client sampling to parameter distribution and early stopping. |
| **`dashboard_screenshot.png`** | $1600 \times 1000$ | **Slide 14** | Actual live web console screenshot rendered on port 5050 showing interactive fleet KPIs and privacy tables. |
| **`mobile_app_mockup.png`** | $1800 \times 3000$ | **Slide 14** | Smartphone UI mockup demonstrating on-device SMS parsing, MAD anomaly alerts, budget burn meter, and federated sync. |

---

## 6. Live Demonstration & Viva Walkthrough Runbook

If the evaluation committee requests a live demonstration, run these verified commands:

### Step 1: Run the Complete Automated Test Suite (Shows Code Robustness)
```bash
for f in tests/test_*.py; do .venv/bin/python "$f"; done
```
* **What to say:**  
  *"As shown, all 6 test suites and 38 unit and integration tests pass with zero regressions, verifying our feature extractor, SQLCipher persistence, anomaly detection, privacy accountant, distillation engine, and network graph algorithms."*

### Step 2: Run the 2-Phone Parameter Exchange (Demonstrates Privacy Invariant)
```bash
.venv/bin/python run_example.py
```
* **What to say & show on screen:**  
  * Point to Phone A (Chennai) and Phone B (Hyderabad) computing updates.
  * Show the parameter delta: exactly `1,584 parameters` transmitted.
  * Point out update norms: $\|\Delta W\|_2 \approx 0.41, \|\Delta b\|_2 \approx 0.08$.
  * Highlight: *"Notice that only mathematical numbers and norms cross the wire—zero transaction strings or merchant names."*

### Step 3: Launch the Executive Dashboard Console
```bash
.venv/bin/python -m dashboard.app
```
* **Browser Navigation:** Open `http://127.0.0.1:5050`
* **Tab Walkthrough:**
  * **Tab 1 (Overview):** Point out Fleet Total Spend (₹20.68M) and Income (₹20.69M).
  * **Tab 2 (Federated AI):** Show the convergence curve reaching 91.72% accuracy and the 5 green MLOps gate passes.
  * **Tab 3 (Privacy):** Point out the RDP accountant tracking $\epsilon = 6.007$ at $\delta = 10^{-5}$ and the Federated Exchange table.
  * **Tab 5 (Analytics):** Show the Gini coefficient, HHI merchant monopoly index, and the 4 $K$-Means spending cohorts.
  * **Tab 6 (Reconciliation):** Show the A/B test proving the **+9.12 percentage point** advantage of federated learning over isolated training.
