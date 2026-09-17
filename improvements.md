# BSI Engine — `improvements.md`

## Purpose

This document is a **practical improvement roadmap** for the Behavioral Spending Insights (BSI) Engine. It is intentionally conservative: recommendations are included because they improve scientific validity, privacy assurance, robustness, interpretability, deployment quality, or dashboard usability — **not because they sound fashionable**.

The recommendations are based on:

1. The current BSI architecture and README.
2. Current federated-learning/privacy research themes.
3. Established privacy/accessibility guidance.
4. A strict distinction between:
   - improvements that change the **mathematics/model**,
   - improvements that strengthen **experimentation/evidence**,
   - improvements that strengthen **engineering/security**, and
   - improvements that are **UI-only**.

### Important scope constraint

The dashboard recommendations in this document are deliberately **UI-only**. They should not change the underlying mathematical definitions, aggregation equations, privacy accounting, thresholds, model outputs, or API semantics. The dashboard should become easier to understand and audit **without changing what the system computes**.

---

# 1. Current BSI architecture — what should be preserved

The current project already has a coherent edge-to-cloud pipeline:

```text
Financial SMS / notifications
        ↓
On-device parser + sanitizer
        ↓
Encrypted local storage
        ↓
Feature engineering
        ↓
Local training
        ↓
Parameter delta
        ↓
L2 clipping
        ↓
Secure aggregation / masking
        ↓
Central aggregation
        ↓
Differential privacy
        ↓
Global model
        ↓
Distillation / quantized student
        ↓
Mobile model update
```

The README also contains local anomaly detection, forecasting, econometric/behavioral analytics, reconciliation, a REST API, and three dashboard views.

This is a good foundation. **Do not add more algorithms merely to make the architecture look bigger.**

The biggest opportunity is to make the existing claims more rigorous and easier to audit.

---

# 2. Priority map

## P0 — Do first

These provide the largest improvement in scientific credibility.

| Improvement | Why it matters | Changes mathematics? |
|---|---|---|
| Formal threat model | Makes privacy claims precise | No |
| Client-level vs record-level DP definition | Prevents ambiguous privacy claims | Potentially |
| Strong FL baselines | Establishes whether BSI actually improves FL | Yes, experiments only |
| Non-IID evaluation | Matches the real mobile setting | No |
| Privacy attack evaluation | Tests whether privacy protection works empirically | No |
| DP privacy-budget sweep | Demonstrates privacy–utility trade-off | No |
| Repeated-seed statistical evaluation | Makes results reproducible | No |
| Remove/soften absolute privacy claims | Prevents overclaiming | No |
| Separate exact reconciliation from DP outputs | Avoids conceptual inconsistency | Potentially |
| Dataset/data-generation documentation | Establishes external validity | No |

## P1 — High-value

| Improvement | Why it matters |
|---|---|
| Client dropout experiments | Tests real FL reliability |
| Communication-cost accounting | Quantifies the main FL systems cost |
| Device heterogeneity simulation | Models realistic phones |
| Model-size/latency/energy evaluation | Establishes edge feasibility |
| Robust aggregation baselines | Tests poisoning/noisy-client resilience |
| Calibration and confidence reporting | Makes predictions safer |
| Privacy leakage dashboard | Makes privacy measurable |
| Experiment configuration/versioning | Reproducibility |
| Data-quality monitoring | Prevents parser errors from contaminating training |

## P2 — Valuable after P0/P1

| Improvement | Why it matters |
|---|---|
| Personalization experiments | Useful if users have highly different spending distributions |
| Better merchant normalization | Improves upstream data quality |
| More realistic notification formats | Improves parser robustness |
| Continual-learning experiments | Handles changing spending behavior |
| Model compression benchmark | Stronger edge deployment evidence |
| Fairness/coverage analysis | Detects uneven performance across cohorts |
| Longitudinal drift analysis | Tests stability over time |

## Avoid unless evidence justifies them

- Adding an LLM simply because it is an LLM.
- Adding blockchain.
- Adding homomorphic encryption everywhere.
- Adding reinforcement learning without a decision/control problem.
- Adding graph neural networks without a graph prediction problem.
- Adding extra econometric metrics just to increase dashboard size.
- Calling the architecture "zero-knowledge" unless an actual zero-knowledge cryptographic protocol is implemented.
- Claiming "unhackable", "re-identification impossible", or equivalent absolute guarantees.

---

# 3. Most important scientific improvement: define the research question

The project should not be framed merely as:

> "We built a federated spending analytics platform."

A stronger research framing is:

> **Can privacy-preserving federated learning provide useful behavioral spending intelligence on heterogeneous mobile data while maintaining a measurable privacy guarantee and acceptable communication/computation cost?**

This creates three measurable axes:

```text
                    BSI
                     │
       ┌─────────────┼─────────────┐
       ↓             ↓             ↓
     Utility       Privacy       Efficiency
       │             │             │
     Macro-F1       ε, δ        bytes/client
     accuracy      attacks      latency
     calibration    leakage     energy
       │             │             │
       └─────────────┼─────────────┘
                     ↓
             Privacy–Utility–
             Efficiency trade-off
```

This is much more meaningful than simply adding more models.

---

# 4. Formalize the threat model

Create a dedicated section in the technical documentation/paper.

Define exactly what each actor can and cannot see.

## 4.1 Honest-but-curious server

State whether the central server is assumed to:

- follow the protocol,
- attempt to inspect individual updates,
- possess auxiliary information,
- observe participation metadata,
- observe aggregate outputs.

## 4.2 Malicious clients

Define whether clients may:

- send malformed updates,
- send extreme updates,
- perform label flipping,
- attempt model poisoning,
- collude.

## 4.3 Network attacker

Define protection against:

- passive interception,
- replay,
- tampering,
- endpoint impersonation.

## 4.4 Collusion assumptions

For secure aggregation, document:

- minimum cohort size,
- dropout assumptions,
- number of clients required for an aggregate,
- what happens if clients collude,
- what happens if the server colludes with clients.

Do not say that the server can "never" learn anything unless the exact protocol and threat model justify that statement.

---

# 5. Fix the terminology around "zero knowledge"

The current README calls the system a "Zero-Knowledge Guarantee" and describes a "Zero-Knowledge Channel".

That terminology should be changed unless the project actually implements a cryptographic zero-knowledge proof system.

Recommended terminology:

> **Privacy-Preserving Federated Learning Architecture**

or:

> **Secure Aggregation and Differential Privacy Layer**

or:

> **Privacy-Preserving Edge-to-Cloud FL Pipeline**

"Federated learning" does not by itself imply zero knowledge. Secure aggregation and differential privacy address different leakage channels and should be described separately.

---

# 6. Define the privacy guarantee precisely

The project should explicitly distinguish:

### Client-level DP

Protects whether a client participated in training.

### Record-level DP

Protects an individual transaction/record.

These are not interchangeable.

For a financial application, state explicitly which one the implementation provides.

Also document:

- adjacency definition,
- clipping bound `C`,
- noise multiplier,
- client sampling rate,
- number of rounds,
- privacy accountant,
- δ,
- final ε,
- composition method,
- minimum participation threshold.

A privacy number without these assumptions is not sufficient evidence.

---

# 7. Build a complete DP experiment

Do not report only one privacy budget.

Run a controlled sweep such as:

```text
ε ∈ {0.5, 1, 2, 4, 8, ∞}
```

For each configuration report:

- accuracy,
- macro-F1,
- per-class F1,
- calibration,
- convergence rounds,
- communication cost,
- privacy budget,
- attack success.

The goal is to produce a **privacy–utility curve**.

Do not select the privacy value after seeing which one gives the best accuracy.

---

# 8. Audit the current DP formulation

The README currently specifies clipping followed by Gaussian noise and RDP accounting.

Keep the mathematical implementation stable unless an audit finds an error, but independently verify:

1. Is clipping applied to the complete update or only part of it?
2. Is the clipping norm correctly defined?
3. Is noise calibrated to the actual sensitivity?
4. Is noise applied to the sum or average consistently?
5. Is client sampling accounted for?
6. Are all rounds composed?
7. Is δ explicitly reported?
8. Is the final epsilon reproducible from configuration?
9. Are failed/dropout rounds accounted for?
10. Is privacy spending associated with model releases as well as training?

Add an automated privacy-accounting test that recomputes the final budget from configuration.

---

# 9. Do not use the current adversary-advantage expression as a blanket privacy proof

The current README presents:

```text
(e^ε - 1) / (e^ε + 1)
```

as an "adversary advantage ceiling".

Do not present this as a general proof that individuals cannot be re-identified.

Instead:

- use the formal DP definition and accountant as the primary privacy guarantee;
- use empirical attack evaluation as evidence;
- explain what the theoretical bound means under its exact assumptions;
- avoid the phrase "cryptographic plausible deniability".

Differential privacy and cryptographic security are different concepts.

---

# 10. Make non-IID data a first-class experiment

This is one of the most important improvements.

Mobile users naturally have different transaction distributions.

Construct controlled heterogeneous partitions.

For example:

```text
Dirichlet α = 10       → almost IID
Dirichlet α = 1
Dirichlet α = 0.5
Dirichlet α = 0.1      → strongly heterogeneous
```

Then compare performance across:

- FedAvg
- FedProx
- SCAFFOLD
- FedAvgM/FedOpt family where appropriate
- the current BSI approach

The point is not to add algorithms randomly.

The point is to answer:

> **How does the system behave when users genuinely have different spending distributions?**

FedProx, for example, is specifically designed to reduce client drift in heterogeneous settings. [Web research reference: recent FL reviews discuss this role.]

---

# 11. Establish strong baselines

At minimum, build an experimental matrix containing:

```text
1. Centralized training
2. Local-only training
3. FedAvg
4. FedProx
5. SCAFFOLD
6. A server-side adaptive optimizer where appropriate
7. BSI full configuration
```

Do not compare only "local vs federated".

A strong paper needs to show where BSI stands against established alternatives.

---

# 12. Add ablation studies

Run the complete system and remove one component at a time.

Example:

```text
Full BSI
  ↓
- DP
  ↓
- Secure Aggregation
  ↓
- Clipping
  ↓
- Distillation
  ↓
- heterogeneity mitigation
```

Measure:

- accuracy,
- macro-F1,
- privacy,
- communication,
- latency.

This tells the reviewer whether every component is actually useful.

---

# 13. Evaluate privacy attacks

This is one of the highest-value additions.

At minimum evaluate:

## Membership inference

Can an attacker infer whether a user's data contributed to training?

Report:

- attack accuracy,
- AUC,
- precision,
- recall,
- advantage.

Compare:

```text
No privacy
FL only
FL + SecAgg
FL + DP
FL + SecAgg + DP
```

## Update reconstruction / inversion

Test whether sensitive information can be inferred from exposed updates in a deliberately weakened configuration.

Show that:

- plain updates leak more;
- clipping limits update sensitivity;
- secure aggregation prevents the server from observing an individual update;
- DP reduces residual inference risk at the model/output level.

The purpose is not to claim perfect security.

The purpose is to **measure leakage under defined attacks**.

---

# 14. Evaluate poisoning robustness

Because federated systems accept updates from multiple clients, test:

- label-flipping clients,
- random-noise clients,
- extreme-update clients,
- a small malicious-client fraction.

Try:

```text
0%
1%
5%
10%
20%
```

malicious clients.

Compare the baseline aggregator with robust aggregation approaches where justified.

If BSI does not defend against poisoning, say so clearly.

Do not imply that DP or secure aggregation automatically prevents poisoning.

---

# 15. Add client dropout experiments

Mobile clients are unreliable.

Simulate:

```text
0%
5%
10%
20%
30%
```

client dropout.

Measure:

- convergence,
- successful rounds,
- aggregate availability,
- privacy accounting,
- final accuracy.

This is particularly important for cross-device FL.

---

# 16. Model device heterogeneity

Do not assume every phone behaves like a workstation.

Simulate device tiers:

```text
Low-end
Mid-range
High-end
```

with different:

- CPU time,
- memory,
- local dataset size,
- battery budget,
- network conditions.

Measure:

- median latency,
- P95 latency,
- completion rate,
- communication volume.

---

# 17. Quantify communication cost

Federated learning moves computation to clients, but communication remains a major systems cost.

For every round report:

```text
Model size
Bytes uploaded/client
Bytes downloaded/client
Total fleet bytes
Number of participating clients
Round duration
```

Then report cumulative communication over the entire training run.

This gives BSI a meaningful **efficiency story** rather than a generic "privacy-preserving" story.

---

# 18. Evaluate edge inference properly

The current project already has a distilled/quantized student model.

Turn that into a formal benchmark.

Report:

| Metric | Teacher | Student |
|---|---:|---:|
| Accuracy | | |
| Macro-F1 | | |
| Model size | | |
| Parameters | | |
| RAM | | |
| Median latency | | |
| P95 latency | | |
| Energy/inference if measurable | | |

Do not call a model "battery efficient" unless battery/energy is actually measured.

---

# 19. Separate training and inference claims

The system has:

- local training,
- local inference,
- anomaly detection,
- forecasting,
- cloud analytics.

Report them independently.

Do not let a fast inference benchmark imply that training is also cheap.

---

# 20. Improve the transaction parser before improving the model

The upstream parser can dominate downstream accuracy.

Build a parser test corpus containing:

- different banks,
- different SMS formats,
- UPI variants,
- card notifications,
- ATM messages,
- refunds,
- reversals,
- failed transactions,
- partial identifiers,
- international formats,
- different number formats,
- multiple languages if supported.

Report:

```text
amount extraction F1
merchant extraction F1
transaction-type accuracy
date extraction accuracy
channel classification accuracy
```

A model cannot compensate for systematically corrupted input.

---

# 21. Add parser robustness / schema versioning

Use:

```text
parser_schema_version
bank_format_version
normalization_version
feature_schema_version
```

in the local pipeline.

This allows you to determine whether a model change or parser change caused a performance change.

---

# 22. Merchant normalization needs explicit evaluation

Create a canonicalization benchmark:

```text
SWIGGY
SWIGGY BANGALORE
SWIGGY*ONLINE
UPI-SWIGGY
SWIGGY PVT LTD
```

→

```text
SWIGGY
```

Report:

- precision,
- recall,
- canonicalization accuracy,
- false merges,
- false splits.

False merchant merges can create misleading behavioral analytics.

---

# 23. Improve the dataset methodology

The strongest version of the paper should make it impossible for a reviewer to ask:

> "Where did these transaction distributions come from?"

Document:

- source,
- licensing,
- preprocessing,
- synthetic-generation procedure if applicable,
- category distribution,
- transaction count distribution,
- user activity distribution,
- geographic distribution,
- missingness,
- class imbalance.

If using synthetic data, explicitly label it as synthetic.

Do not present synthetic data as evidence of real-world deployment performance.

---

# 24. Avoid data leakage

For time-dependent financial data, use chronological splitting where appropriate.

Do not randomly mix future transactions into training if the intended task is future prediction.

For user-level evaluation, consider:

```text
train users
validation users
test users
```

when testing generalization to unseen users.

For longitudinal evaluation:

```text
past → training
later period → validation
future period → test
```

This is much stronger than random row splitting for many behavioral tasks.

---

# 25. Handle class imbalance explicitly

Transaction categories may be heavily imbalanced.

Report:

- macro-F1,
- weighted-F1,
- per-class recall,
- balanced accuracy,
- confusion matrix.

Accuracy alone can hide poor minority-class performance.

---

# 26. Add calibration

For a financial system, "confidence" matters.

Evaluate:

- reliability diagram,
- Expected Calibration Error (ECE),
- Brier score.

If the model says:

```text
Food: 0.95
```

the probability should mean something.

Do not expose raw probabilities to users as financial certainty.

---

# 27. Add temporal drift evaluation

Spending behavior changes.

Test:

```text
Month 1 → Month 2
Month 2 → Month 3
...
```

and introduce controlled distribution shifts.

Measure:

- accuracy degradation,
- macro-F1 degradation,
- retraining frequency,
- privacy cost of retraining.

This turns BSI into a more realistic continual system.

---

# 28. Consider personalization only if experiments justify it

A global model may not be optimal for every user.

Potential future comparison:

```text
Global FL
Personalized FL
Local fine-tuning
Global + personalization layer
```

But do this only after establishing the global baseline.

Personalization is valuable because financial behavior is highly individual, but it should be an experimentally justified extension — not a buzzword.

---

# 29. Fairness / subgroup analysis

If the system reports regional or cohort-level insights, measure whether model quality varies across groups.

Use only groups that are ethically and legally justified by the dataset.

Measure:

- macro-F1 by group,
- calibration by group,
- error rate by group,
- representation count.

Avoid inferring sensitive demographic attributes from spending behavior.

---

# 30. Add a privacy budget ledger

Every model release should have a record like:

```text
Model version: v1.4
Rounds: 18
Clients sampled: ...
Sampling rate: ...
Clipping C: ...
Noise multiplier: ...
ε: ...
δ: ...
Accountant: ...
Release timestamp: ...
```

This makes privacy an auditable engineering property.

---

# 31. Add minimum cohort-size protection

Avoid publishing granular statistics when the population is too small.

Example policy:

```text
n < k → suppress / aggregate
n ≥ k → publish
```

The exact `k` should be justified for the threat model rather than arbitrarily advertised as a privacy guarantee.

This is especially relevant for regional, merchant, cohort, or behavioral breakdowns.

---

# 32. Add output-side privacy controls

Even if model training is private, the dashboard itself can leak information.

Audit:

- small groups,
- rare merchants,
- rare categories,
- unusual time windows,
- regional slices,
- repeated queries.

A privacy-preserving backend can still expose sensitive information through overly granular analytics.

---

# 33. Add a data-minimization audit

For every field, ask:

> Does BSI actually need this?

Classify fields:

```text
Required
Useful
Optional
Never collect
```

For example, if a feature can be represented as a derived value rather than retaining raw text, prefer the derived representation where feasible.

This aligns with established privacy-by-design/data-minimization principles.

---

# 34. Security hardening

Add:

- TLS for transport,
- certificate validation,
- authenticated clients,
- rotating credentials,
- replay protection,
- nonce/timestamp validation,
- request-size limits,
- rate limiting,
- schema validation,
- secure secret storage,
- dependency scanning,
- audit logging,
- signed model packages.

Do not claim these are implemented until they actually are.

---

# 35. Model update integrity

The server should verify that an incoming update:

- corresponds to an authenticated client/session,
- has the expected model version,
- has the expected tensor shapes,
- passes bounds checks,
- has not been replayed.

A model-update envelope could contain:

```text
client/session identifier
model_version
round_id
schema_version
tensor_hash
timestamp/nonce
protocol_version
```

Do not put raw transaction data into the envelope.

---

# 36. Reproducibility

Create one experiment configuration file.

For example:

```yaml
experiment:
  seed: 42
  clients: 100
  rounds: 18
  local_epochs: 2

privacy:
  clipping_norm: ...
  noise_multiplier: ...
  delta: ...
  accountant: rdp

data:
  partition: dirichlet
  alpha: 0.5

model:
  architecture: ...
  optimizer: ...
```

Every result should be reproducible from configuration.

---

# 37. Statistical rigor

Run multiple seeds.

Recommended:

```text
5 seeds minimum
10 seeds preferred for key experiments
```

Report:

```text
mean ± standard deviation
```

and confidence intervals where useful.

Do not report a single lucky run.

Use paired statistical comparisons where appropriate.

---

# 38. Build an experiment registry

Each experiment should receive:

```text
experiment_id
git_commit
dataset_version
config_hash
seed
timestamp
model_version
results
```

This makes the paper defensible months later.

---

# 39. Make the "18.7 percentage point improvement" defensible

The current README reports a +18.7 percentage-point federated improvement.

Do not present that as a headline result until it has:

- a precisely defined baseline,
- identical train/test splits,
- multiple seeds,
- confidence intervals,
- appropriate metrics,
- a statistical test where applicable.

Then report:

> `18.7 ± X percentage points`

if that is what the experiments actually show.

---

# 40. Reconsider "zero distortion" reconciliation language

The current reconciliation view describes arithmetic comparisons and claims 0.00% distortion.

This is useful as a **pipeline integrity test**, but it should not be confused with model accuracy or DP utility.

Separate:

### A. Arithmetic reconciliation

"Did the implemented aggregation reproduce the intended aggregate?"

from:

### B. Privacy-preserving release

"How much information/utility changes after privacy mechanisms?"

from:

### C. Model performance

"How accurate is the learned model?"

These are three different concepts.

---

# 41. Keep the reconciliation view — but reposition it

The reconciliation screen is valuable.

Rename its purpose internally as:

> **Pipeline Integrity & Reconciliation**

rather than:

> Proof that privacy introduces zero distortion.

It should answer:

- Are totals consistent?
- Did records get dropped?
- Did category mapping change?
- Did aggregation produce unexpected discrepancies?
- What is the exact difference?

---

# 42. Econometric analytics: reduce rather than expand

The current dashboard contains many advanced analytics:

- Gini,
- HHI,
- PPP,
- cross-price elasticity,
- cashflow fragility,
- behavioral cohorts,
- timing profiles,
- salary-day effects,
- debt-cycle netting,
- anomaly detection,
- forecasting.

This breadth is impressive, but **more metrics are not automatically more meaningful**.

For the main dashboard, keep only analytics with a clearly defined user or research purpose.

Move experimental/secondary analytics into an "Advanced Analytics" area.

---

# 43. Be careful with economic/regulatory terminology

The current README contains phrases such as:

- "Basel III-inspired household risk stratification"
- "UN benchmark"
- "US DOJ standard"
- "cryptographic proof"

These should be reviewed individually.

Prefer:

> "BSI-defined metric inspired by..."

when that is what it is.

Do not imply regulatory endorsement or that a household metric is itself a formal regulatory standard.

---

# 44. Avoid unsupported financial recommendations

The system should present:

```text
observed metric
trend
confidence/uncertainty
method
```

rather than pretending to provide:

```text
guaranteed financial advice
creditworthiness
fraud confirmation
solvency certainty
```

For example:

Bad:

> "User is financially vulnerable."

Better:

> "Cash-flow stress indicator is elevated under the configured BSI rule."

This keeps the system interpretable and scientifically defensible.

---

# 45. Add uncertainty to forecasting

For Holt-Winters forecasts, don't show only:

```text
₹12,450
```

Show:

```text
Forecast: ₹12,450
Expected range: ₹11,300–₹13,700
```

if the implementation supports a defensible interval.

If it does not, label the value as a point forecast rather than implying certainty.

---

# 46. Add forecasting baselines

Compare the existing forecasting method with simple baselines:

- naive last-value,
- seasonal naive,
- moving average,
- exponential smoothing,
- Holt-Winters.

Only claim an improvement if BSI actually beats these baselines.

---

# 47. Anomaly detection needs an evaluation dataset

Isolation Forest is currently used for anomaly scoring.

The dashboard should not imply:

> anomaly = fraud.

Instead:

> anomaly = statistically unusual behavior under the configured detector.

Evaluate it using:

- synthetic injected anomalies,
- a labeled anomaly dataset if available,
- precision,
- recall,
- PR-AUC,
- false-positive rate.

---

# 48. Remove arbitrary significance from p-values if not statistically justified

The current README maps thresholds such as:

```text
p < 0.001 → critical
p < 0.01 → elevated
p ≥ 0.05 → typical
```

Be careful.

An anomaly score from Isolation Forest and a Gaussian z-score p-value are not automatically equivalent evidence.

If both are used, explain that they are separate signals.

Do not imply a p-value is automatically a probability that a transaction is fraudulent.

---

# 49. Dashboard redesign — objective

The dashboard should answer five questions immediately:

1. **What is happening?**
2. **How reliable is the result?**
3. **How private is the system?**
4. **How is the federated model performing?**
5. **What should I investigate next?**

Do not make the dashboard a wall of metrics.

---

# 50. Recommended visual theme

## Primary theme: "Calm Financial Intelligence"

Use a light-first theme.

### Background

```text
Page background:     #F7F9FC
Card background:     #FFFFFF
Secondary surface:   #EEF2F7
Border:              #D9E0EA
```

### Text

```text
Primary text:        #172033
Secondary text:      #536176
Muted text:          #748197
```

### Primary brand

```text
Deep Navy:           #17324D
Blue:                #2563EB
```

### Positive / healthy

```text
Green:               #16845B
Light green surface: #E8F6EF
```

### Warning

```text
Amber:               #B7791F
Light amber surface: #FFF6DD
```

### Critical

```text
Red:                 #C2413A
Light red surface:   #FDECEC
```

### Privacy

Use a restrained purple/indigo accent:

```text
Privacy Indigo:      #5B5BD6
```

### Charts

Use a small, consistent categorical palette rather than a rainbow.

The objective is:

> **navy + blue + green + amber + red + indigo**

not:

> "every chart has a different color."

---

# 51. Why this theme

Financial dashboards need:

- high information density,
- clear hierarchy,
- long-session readability,
- strong numeric legibility,
- restrained use of color.

A mostly neutral background keeps attention on data.

Color should identify:

```text
status
direction
risk
privacy state
selected series
```

—not decorate every component.

---

# 52. Accessibility requirements

Target **WCAG 2.2 AA**.

At minimum:

- normal text contrast ≥ 4.5:1;
- large text ≥ 3:1;
- meaningful UI components/graphics ≥ 3:1;
- keyboard focus must be visible;
- do not rely on color alone.

Reference: W3C WCAG 2.2.

For example:

```text
▲ +12.4%   Green   "Increase"
▼ -8.1%    Red     "Decrease"
```

Do not rely only on green/red.

Use:

- arrows,
- labels,
- icons,
- values,
- patterns/line styles where useful.

---

# 53. Main dashboard layout

Recommended structure:

```text
┌────────────────────────────────────────────────────┐
│ BSI Engine                         Privacy: ACTIVE │
│ Federated Behavioral Intelligence                 │
├────────────────────────────────────────────────────┤
│                                                    │
│  Fleet Devices   Spend      Savings      Model F1 │
│      100        ₹XX.XL       ₹XX.XL        88.4%  │
│                                                    │
├───────────────────────────────┬────────────────────┤
│ Spending Trend                │ Federated Health   │
│                               │                    │
│ line chart                    │ Round 18 / 18      │
│                               │ ε / δ              │
│                               │ participants       │
├───────────────────────────────┼────────────────────┤
│ Category Distribution         │ Privacy Status     │
│                               │                    │
│ horizontal bars               │ SecAgg ✓           │
│                               │ DP ✓               │
│                               │ Clipping ✓         │
├───────────────────────────────┴────────────────────┤
│ Key Insights / Alerts                              │
└────────────────────────────────────────────────────┘
```

---

# 54. KPI card design

Every KPI card should contain:

```text
LABEL
value
unit
trend/context
small explanation
```

Example:

```text
MODEL MACRO-F1
0.884
↑ 3.2 pp vs local-only
18 federated rounds
```

Avoid:

```text
MODEL
88.4%
```

with no explanation.

---

# 55. Privacy should have its own visible status

Create a dedicated card:

```text
PRIVACY STATUS

● Protected

Secure aggregation       ✓
Client clipping          ✓
Differential privacy     ✓

ε = 3.84
δ = 1e-5
Round = 18
```

Clicking the card should open the detailed privacy ledger.

Do not show a green shield simply because some privacy mechanism exists.

The status should reflect actual configured state.

---

# 56. Federated learning status card

Show:

```text
FEDERATED TRAINING

Round                    18 / 18
Active clients            82
Client completion         91%
Global Macro-F1            0.884
Communication              2.1 MB/client
```

A small convergence chart should show:

```text
round → performance
```

and optionally:

```text
round → privacy budget
```

Use separate axes rather than combining incomparable units on one chart.

---

# 57. Use "metric → interpretation"

Every advanced metric should have a tooltip.

Example:

```text
HHI 1,240
ⓘ Measures concentration of merchant spending.
```

Do not put the mathematical formula directly into the main UI.

Provide:

```text
Definition
Formula
Data source
Interpretation
Caveat
```

inside an expandable "Method" panel.

---

# 58. Dashboard navigation

Recommended navigation:

```text
Overview
│
├── Federated AI
│
├── Privacy
│
├── Spending
│
├── Analytics
│
├── Reconciliation
│
└── System
```

Avoid three unrelated pages that require users to remember where a metric lives.

---

# 59. Recommended "Federated AI" page

Sections:

### Training overview

- current round,
- clients,
- convergence,
- Macro-F1.

### Client participation

- participation distribution,
- dropout rate,
- regional participation.

### Model performance

- accuracy,
- macro-F1,
- per-class F1,
- confusion matrix.

### Efficiency

- model size,
- upload/download,
- training latency,
- inference latency.

### Model version

- version,
- hash,
- release date.

---

# 60. Recommended "Privacy" page

Sections:

### Privacy budget

```text
ε
δ
rounds
sampling rate
clipping C
noise multiplier
accountant
```

### Protection layers

```text
Raw data stays on device        ✓
Secure aggregation              ✓
Update clipping                 ✓
Differential privacy             ✓
Encrypted transport             ✓
```

### Privacy ledger

A table:

```text
Round | Clients | Noise | ε spent | Cumulative ε
```

### Attack evaluation

If implemented:

```text
Membership inference AUC
Update reconstruction result
```

This is much more meaningful than a generic "Privacy: 100%" score.

---

# 61. Recommended "Spending" page

Keep this user-facing and simple:

- total spend,
- spend trend,
- category distribution,
- recurring commitments,
- timing patterns,
- savings rate.

Use horizontal bars for categories when there are many categories.

Avoid pie charts with 12+ slices.

---

# 62. Recommended "Advanced Analytics" page

Put:

- Gini,
- HHI,
- regional statistics,
- cross-category correlations,
- cohorts,
- forecasting,
- stress testing,
- debt graph

here.

This prevents the main dashboard from becoming overwhelming.

---

# 63. Recommended "Reconciliation" page

Make it explicitly a validation screen.

Top banner:

```text
PIPELINE INTEGRITY
Last validation: 18 Sep 2026 00:42
Status: PASS
```

Then:

```text
Raw aggregate
Processed aggregate
Difference
Relative difference
```

Use exact numeric differences rather than only green checkmarks.

---

# 64. Do not expose raw transaction examples in a production-style dashboard

The current README describes a sample raw microdata widget.

That is useful for a **research demonstration** but should be clearly marked:

> "Simulated edge data — demonstration only"

Never make a dashboard screenshot look as though real users' raw financial transactions are visible centrally.

For the paper/demo:

- show synthetic examples,
- redact identifiers,
- watermark the view as simulated.

---

# 65. Charts to prefer

Use:

### Time trends

Line chart.

### Categories

Horizontal bar chart.

### Distribution

Histogram / box plot.

### Comparison

Grouped bar chart.

### Federated convergence

Line chart.

### Privacy–utility

Scatter/line plot.

### Regional comparison

Horizontal bars or carefully designed map if geography is genuinely relevant.

### Correlation

Heatmap.

### Network/debt

Network graph only when it answers a specific question.

---

# 66. Charts to avoid

Avoid:

- 3D charts,
- decorative gauges,
- donut charts with many categories,
- excessive gradients,
- rainbow palettes,
- chart junk,
- multiple unrelated axes,
- animations that obscure values.

The dashboard should look like a **scientific/financial monitoring system**, not a gaming dashboard.

---

# 67. Typography

Recommended:

```text
Inter
```

or another highly legible sans-serif.

Hierarchy:

```text
Page title       24–28 px
Section title    16–20 px
KPI number       28–36 px
Body             14–16 px
Caption          12–13 px
```

Use font weight to create hierarchy rather than many colors.

---

# 68. Spacing

Use an 8-point spacing system:

```text
8
16
24
32
40
48
```

Cards should have consistent padding.

Avoid every widget having a different corner radius, padding, and shadow.

---

# 69. Cards

Use:

- subtle border,
- minimal shadow,
- moderate radius,
- consistent padding.

Avoid:

```text
huge glowing cards
neon borders
glassmorphism everywhere
```

The project is technical and research-oriented; the UI should communicate credibility.

---

# 70. Interaction principles

Every interaction should answer:

> What changed because I clicked this?

Use:

- hover/focus states,
- clear selected states,
- persistent filters,
- breadcrumbs where needed,
- reset filters.

Do not hide important information behind hover-only interactions.

---

# 71. Progressive disclosure

The user should see:

```text
simple summary
      ↓
more detail
      ↓
methodology
      ↓
raw/technical evidence
```

Example:

```text
Model F1: 88.4%
   ↓ click
Per-class F1
   ↓
Confusion matrix
   ↓
Dataset split
   ↓
Experiment configuration
```

This is better than putting every technical detail on the first screen.

---

# 72. Dashboard copywriting

Use precise labels.

Bad:

> "AI Intelligence Score"

Better:

> "Macro-F1"

Bad:

> "Privacy Guaranteed"

Better:

> "DP budget: ε = X, δ = Y"

Bad:

> "Fraud Detected"

Better:

> "Anomalies flagged"

Bad:

> "Financial Health: Poor"

Better:

> "Cash-flow stress indicator: Elevated"

The UI should describe **what the system measured**, not overstate what it knows.

---

# 73. Add a "Method" drawer

Every advanced visualization should have:

```text
What is this?
How is it calculated?
Data source
Update frequency
Privacy treatment
Interpretation
Limitations
```

This will make the dashboard unusually strong for a research demo.

---

# 74. Add a "System Health" page

Display:

```text
API
Database
Federated aggregator
Snapshot ledger
Model registry
Dashboard
```

with:

```text
Healthy
Degraded
Unavailable
```

Include timestamps and version numbers.

---

# 75. Add model registry information

Every deployed model should display:

```text
Model version
Training round
Architecture
Parameter count
Quantization
Checksum/hash
Training dataset version
Privacy configuration
Release timestamp
```

This is particularly useful for reproducibility.

---

# 76. Make the dashboard responsive

Support:

- desktop,
- laptop,
- tablet.

Do not simply shrink the desktop dashboard onto mobile.

On narrow screens:

```text
2-column → 1-column
```

and prioritize:

```text
KPI
privacy
model health
main trend
```

---

# 77. Add dark mode only if it can be done accessibly

A dark theme is optional.

If added:

- preserve contrast,
- don't simply invert colors,
- retest charts,
- retest focus indicators,
- retest status colors.

WCAG 2.2 requires adequate contrast and distinguishability across relevant states.

---

# 78. Recommended dashboard information architecture

```text
BSI ENGINE
│
├── OVERVIEW
│   ├── Fleet KPIs
│   ├── Spending trend
│   ├── Model health
│   └── Privacy status
│
├── FEDERATED AI
│   ├── Training
│   ├── Convergence
│   ├── Model quality
│   ├── Participation
│   └── Efficiency
│
├── PRIVACY
│   ├── DP
│   ├── Secure aggregation
│   ├── Privacy ledger
│   └── Attack evaluation
│
├── SPENDING
│   ├── Categories
│   ├── Trends
│   ├── Recurring
│   └── Timing
│
├── ADVANCED ANALYTICS
│   ├── Econometrics
│   ├── Cohorts
│   ├── Forecasting
│   ├── Anomalies
│   └── Stress testing
│
├── RECONCILIATION
│   ├── Integrity
│   ├── Aggregate comparison
│   └── Evaluation matrix
│
└── SYSTEM
    ├── API health
    ├── Model registry
    ├── Configuration
    └── Audit log
```

---

# 79. What should NOT change when doing a UI-only redesign

If the current task is explicitly "UI only", do not change:

- formulas,
- model architecture,
- optimizer,
- clipping,
- DP noise,
- privacy accountant,
- thresholds,
- aggregation,
- API field meanings,
- dataset,
- model outputs.

Only change:

- layout,
- typography,
- color,
- spacing,
- navigation,
- chart type,
- labels,
- tooltips,
- information hierarchy,
- accessibility,
- responsive behavior.

This gives you a safe visual redesign without accidentally changing experimental results.

---

# 80. Research-paper experiment matrix

A strong final paper should contain at least these tables/figures.

## Table A — Dataset

- clients
- transactions
- categories
- average transactions/client
- class distribution
- heterogeneity parameters

## Table B — Model comparison

- centralized
- local-only
- FedAvg
- FedProx
- SCAFFOLD
- BSI

## Table C — Privacy

- ε
- δ
- accuracy
- Macro-F1
- attack AUC

## Table D — Efficiency

- communication
- training time
- inference latency
- model size
- memory

## Table E — Robustness

- dropout
- malicious clients
- non-IID severity

## Figure A

Federated convergence.

## Figure B

Privacy–utility curve.

## Figure C

Communication vs performance.

## Figure D

Membership-inference results.

## Figure E

Ablation study.

## Figure F

Edge deployment benchmark.

This is a much stronger evidence package than simply showing the dashboard.

---

# 81. Minimum "strong paper" experiment plan

If time is limited, prioritize this exact sequence:

### Experiment 1 — Baseline

Centralized vs local-only vs FedAvg.

### Experiment 2 — Heterogeneity

FedAvg vs FedProx vs SCAFFOLD under multiple Dirichlet α.

### Experiment 3 — Privacy

ε sweep.

### Experiment 4 — Secure aggregation

Compare privacy layers.

### Experiment 5 — Attack

Membership inference.

### Experiment 6 — Robustness

Client dropout + malicious clients.

### Experiment 7 — Efficiency

Communication + latency + model size.

### Experiment 8 — Ablation

Remove BSI components one by one.

### Experiment 9 — Edge deployment

Teacher vs distilled student.

### Experiment 10 — Statistical reproducibility

5–10 seeds.

If these experiments are done well, the project becomes substantially more defensible scientifically.

---

# 82. What would make BSI genuinely impactful

Impact will not come from having the longest feature list.

It will come from demonstrating:

> **Sensitive financial intelligence can be learned collaboratively without centralizing raw transactions, while quantifying the exact trade-offs between privacy, accuracy, robustness and deployment cost.**

That is a meaningful claim.

The project should therefore optimize for:

```text
Trust
   +
Evidence
   +
Reproducibility
   +
Useful analytics
   +
Realistic deployment
```

not:

```text
more algorithms
+
more dashboard widgets
+
more buzzwords
```

---

# 83. Recommended final project structure

A clean repository could eventually look like:

```text
BSI/
├── edge/
│   ├── ingestion/
│   ├── parser/
│   ├── features/
│   ├── local_training/
│   └── inference/
│
├── federated/
│   ├── client/
│   ├── server/
│   ├── aggregation/
│   ├── secure_aggregation/
│   └── privacy/
│
├── analytics/
│   ├── behavioral/
│   ├── anomaly/
│   ├── forecasting/
│   └── econometrics/
│
├── evaluation/
│   ├── baselines/
│   ├── non_iid/
│   ├── privacy_attacks/
│   ├── robustness/
│   ├── efficiency/
│   └── ablations/
│
├── dashboard/
│   ├── pages/
│   ├── components/
│   ├── charts/
│   └── theme/
│
├── experiments/
│   ├── configs/
│   ├── seeds/
│   └── results/
│
├── contracts/
├── tests/
├── artifacts/
├── docs/
└── improvements.md
```

---

# 84. Definition of done

BSI should be considered "research-ready" only when:

### Scientific

- [ ] Research question is explicit.
- [ ] Novel contribution is explicitly stated.
- [ ] Strong baselines are included.
- [ ] Non-IID behavior is evaluated.
- [ ] Ablations are complete.
- [ ] Results use multiple seeds.
- [ ] Confidence intervals/statistical comparisons are reported.

### Privacy

- [ ] Threat model documented.
- [ ] DP adjacency defined.
- [ ] ε and δ reproducible.
- [ ] Privacy accountant validated.
- [ ] Secure aggregation assumptions documented.
- [ ] Membership inference evaluated.
- [ ] Reconstruction/inversion risk evaluated where appropriate.
- [ ] Small-cohort leakage considered.

### Security

- [ ] Authenticated clients.
- [ ] TLS.
- [ ] Replay protection.
- [ ] Model version validation.
- [ ] Update integrity checks.
- [ ] Dependency/security scanning.
- [ ] Secrets are not hard-coded.

### Edge

- [ ] Parser benchmark.
- [ ] Model-size benchmark.
- [ ] CPU latency.
- [ ] P95 latency.
- [ ] RAM.
- [ ] Communication.
- [ ] Energy measurement where possible.

### Dashboard

- [ ] Clear hierarchy.
- [ ] No metric overload.
- [ ] Accessible contrast.
- [ ] Color is not the only signal.
- [ ] Responsive.
- [ ] Methodology available.
- [ ] Privacy state visible.
- [ ] Model version visible.
- [ ] Reconciliation clearly separated from model accuracy.
- [ ] No misleading "guaranteed" language.

---

# 85. Final recommendation

The best version of BSI is **not** a project containing the maximum number of ML methods.

It is a project where every major claim can be answered with:

> **What exactly is the claim?**
>
> **What assumption does it require?**
>
> **How did we measure it?**
>
> **What baseline did we compare against?**
>
> **What happens when privacy gets stronger?**
>
> **What happens when users become more heterogeneous?**
>
> **What happens when clients drop out or attack the system?**
>
> **What does it cost on an actual device?**

If BSI can answer those questions experimentally, it becomes substantially more credible as both a serious engineering project and a research contribution.

---

# 86. External references used for this improvement plan

### Federated learning / privacy

- W3C Web Content Accessibility Guidelines 2.2:
  https://www.w3.org/TR/WCAG22/

- NIST Privacy Framework:
  https://www.nist.gov/privacy-framework

- Recent federated-learning survey literature emphasizes non-IID data, hardware/system heterogeneity, communication overhead, privacy, personalization, and robustness as major research challenges.

- Recent secure-aggregation literature emphasizes that federated learning alone does not guarantee protection from update leakage and that secure aggregation is an important additional protection layer.

### Practical principle

The project should follow a **privacy-by-design** mindset: minimize what leaves the device, define exactly what is exposed, quantify residual risk, and avoid absolute security/privacy claims.

---

# 87. One-line north star

> **Build the smallest set of mechanisms necessary to make BSI demonstrably private, accurate, robust, efficient, interpretable, and reproducible — and then prove each claim experimentally.**
