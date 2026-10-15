# Work Division Plan for BSI (3-Person Team)

This document contains only:
- work division
- prerequisites per person
- pending and remaining implementation work

---

## 1. Low-Interdependency Execution Model

Goal:
- Each person can work in parallel with minimal blockers.

Rule set:
1. Contract-first development in Week 1.
2. After contracts are frozen, each person works independently in their module.
3. Integration is limited to fixed weekly handoff windows.

Fixed interfaces (to reduce coupling):
1. Edge to Federated contract:
- Output: local training tensors and model-update payload format.
- Owner: Yashraj defines schema once, Aditanshu consumes it.
2. Federated to Cloud contract:
- Output: round metrics, privacy metrics, model version metadata.
- Owner: Yashraj defines schema once, Anuj consumes it.
3. Cloud to App contract:
- Output: distilled model package metadata and insight payload structure.
- Owner: Anuj defines API payload once, Aditanshu consumes it.

Mock-first requirement:
- Aditanshu uses mocked backend payloads from Day 3 onward.
- Anuj uses mocked FL round output from Day 3 onward.
- Yashraj validates using synthetic edge tensors from Day 3 onward.


---

## 2. Prerequisites by Person

## Aditanshu (Edge and App)
Prerequisites:
- Flutter and Dart
- Android app lifecycle and permission handling
- Local encrypted storage on mobile
- Basic mobile ML inference (TFLite or ONNX Runtime)
- Flutter testing (unit and widget)

Read first:
- [Project_Flow.md](Project_Flow.md)
- [README.md](README.md)
- [edge/parser.py](edge/parser.py)
- [edge/storage.py](edge/storage.py)
- [edge/device.py](edge/device.py)
- [edge/features.py](edge/features.py)
- [edge/anomaly.py](edge/anomaly.py)
- [edge/recurring.py](edge/recurring.py)
- [edge/forecast.py](edge/forecast.py)

## Yashraj (Federated Core and Evaluation)
Prerequisites:
- Federated learning workflow (FedAvg)
- Differential privacy basics (clip, noise, epsilon-delta)
- Secure aggregation concepts
- Experiment design and model evaluation
- System configuration management

Read first:
- [Project_Flow.md](Project_Flow.md)
- [README.md](README.md)
- [federated/server.py](federated/server.py)
- [federated/client.py](federated/client.py)
- [federated/dp.py](federated/dp.py)
- [federated/secure_agg.py](federated/secure_agg.py)
- [federated/model.py](federated/model.py)
- [config.py](config.py)

## Anuj (Cloud, Dashboard, Reliability)
Prerequisites:
- Python backend development
- Aggregation pipeline design
- Graph analytics basics
- Distillation pipeline understanding
- CI, logging, and deployment basics

Read first:
- [Project_Flow.md](Project_Flow.md)
- [README.md](README.md)
- [cloud/aggregator.py](cloud/aggregator.py)
- [cloud/insights.py](cloud/insights.py)
- [cloud/graph.py](cloud/graph.py)
- [cloud/distill.py](cloud/distill.py)
- [cloud/db.py](cloud/db.py)
- [dashboard/app.py](dashboard/app.py)
- [dashboard/templates/index.html](dashboard/templates/index.html)

---

## 3. Work Division (Implementation)

## Aditanshu
To implement:
1. Flutter app screens for onboarding, transactions, categories, anomalies, recurring, forecast.
2. On-device ingestion flow for SMS/manual entry.
3. Local encrypted storage integration and retrieval layer.
4. Edge feature/inference hooks for real-time UI updates.
5. Adapter layer to map app data to fixed contracts only (no direct dependency on backend internals).
6. Edge-side tests and device-latency profiling.

Deliverables:
- Functional app module with complete local flow.
- Edge test report and latency benchmark report.

## Yashraj
To implement:
1. Federated round flow hardening in [federated/server.py](federated/server.py).
2. Client update validation in [federated/client.py](federated/client.py).
3. DP checks and privacy accounting validation in [federated/dp.py](federated/dp.py).
4. Secure-aggregation behavior validation in [federated/secure_agg.py](federated/secure_agg.py).
5. Canonical schema files for Edge to Federated and Federated to Cloud payloads.
6. Evaluation gate definitions and rollout criteria in [config.py](config.py).
7. Baseline and ablation experiment matrix for paper track.

Deliverables:
- Stable federated training loop with validated privacy metrics.
- Evaluation-gate checklist and experiment matrix.

## Anuj
To implement:
1. Cloud aggregation hardening in [cloud/aggregator.py](cloud/aggregator.py) and [cloud/insights.py](cloud/insights.py).
2. Snapshot schema stability and storage flow in [cloud/db.py](cloud/db.py).
3. Group-split graph metric extension in [cloud/graph.py](cloud/graph.py).
4. Distillation packaging/versioning in [cloud/distill.py](cloud/distill.py).
5. Cloud to App payload contract and API versioning policy.
6. Dashboard API validation and error handling in [dashboard/app.py](dashboard/app.py).
7. CI, logging, and observability baseline for cloud and dashboard.

Deliverables:
- Stable cloud pipeline with reproducible outputs.
- Improved dashboard service and CI/observability setup.

---

## 4. Pending and Yet To Be Done

Common pending items:
1. Real Flutter app implementation (currently not present in repository).
2. Real networked FL backend endpoints for update exchange.
3. Production-grade secure aggregation and TLS-first communication.
4. Real-device scheduling policies (battery, network, idle constraints).
5. Managed database and deployment pipeline.
6. Full automated tests across edge, federated, and cloud layers.
7. Monitoring, drift checks, and rollback workflow.
8. Real-data validation and publication-grade experimental runs.

Person-wise pending checklist:
1. Aditanshu:
- Flutter UI completion
- SMS permission-safe ingestion flow
- Contract adapter completion for app to backend isolation
- Edge integration tests on Android devices
2. Yashraj:
- Freeze canonical payload schemas (v1)
- Federated gate tuning across multiple rounds/seeds
- Privacy-utility ablation experiments
- Baseline comparison protocol finalization
3. Anuj:
- API versioned response contracts (v1)
- Cloud reliability under larger synthetic loads
- Dashboard robustness and API contract validation
- CI and observability rollout

---

## 5. Suggested Timeline

Week 1-2:
- Aditanshu: app skeleton, local storage, and mock-driven UI
- Yashraj: federated configuration plus schema freeze for shared contracts
- Anuj: cloud schema plus versioned API baseline and mock payloads

Week 3-4:
- Aditanshu: complete on-device insights views against stable contracts
- Yashraj: federated round quality checks and gate tuning
- Anuj: complete cloud-to-dashboard flow against stable contracts

Week 5-6:
- Aditanshu: edge test coverage and device benchmarks
- Yashraj: ablation and baseline experiment runs
- Anuj: reliability hardening, CI, and observability

Week 7-8:
- Aditanshu: reproducibility notes and final mobile metrics
- Yashraj: experiment summary and evaluation report
- Anuj: results packaging, plots, and deployment checklist

---

## 6. Dependency Guardrails

1. No cross-module code edits without interface change request.
2. Interface changes allowed only in weekly sync window.
3. Every interface change must preserve backward compatibility for one version.
4. Each module must run with mocks when upstream is unavailable.

Expected outcome:
- Parallel development for all three members with low day-to-day interdependency.
