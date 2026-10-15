# BSI Interface Contracts

This directory **locks down the data shapes** that flow between the three
layers of the BSI pipeline. Once frozen here, any future change (real
networking, the Flutter app, new cloud features) must slot into these shapes —
or require a version bump.

## The three handshakes

```
Phone ──(Payload A)──► Cloud Pipeline ──(Payload B)──► Dashboard App
```

| Handshake | File | Direction |
|---|---|---|
| **Payload A** — federated → cloud ("upload") | `payload_federated_to_cloud.json` | What a phone / federated round sends up to the cloud |
| **Payload B** — cloud → app ("response") | `payload_cloud_to_app.json` | What the cloud sends back to the app or dashboard |
| **API rules** — endpoint naming & versioning | this README | How routes are versioned so nothing breaks |

## Payload A — Federated → Cloud (the upload)

One JSON document per completed round, combining the FL server's round report
and every participant device's privacy-safe `CloudSummary`.

**Ground rules:**

- `schema_version` is always `"1.0"` for now.
- `device_summaries` is the **only** place any phone-level data appears. It
  contains no raw transactions — only counts, totals, histograms and
  user-tagged split events (which the user explicitly opted into sharing).
- `hour_histogram` always has exactly **24 elements** and `dow_histogram`
  exactly **7 elements**, even if all zeros. The cloud pipeline depends on
  fixed-length arrays for aggregation.
- `device_updates` carries per-phone delta *norms* only — never raw weights or
  transactions.
- `round.model_version` comes from `config.MODEL_VERSION` (manual string,
  e.g. `"v1.0.0"`); `round.round_number` is a plain integer.

## Payload B — Cloud → App (the response)

One self-contained analytics package. Any consuming app (the dashboard, a
future Flutter summary screen) can render it without calling anything else.

**What's new vs. what already existed:**

1. `schema_version` at the top — consumers can check the version without
   parsing the URL.
2. `model_package` at the top — "is there a new model?" is answerable at a
   glance (model tag, round, accuracy, latency, distillation info).
3. `group_split` was renamed to `graph_metrics` for clarity. The real payload
   keeps serving `group_split` as a deprecated alias so nothing breaks.

Everything else (`fleet`, `category_breakdown`, `time_of_day`, `day_of_week`,
`regions`, `federated`, `federated_exchange`) is unchanged — the dashboard
continues to read exactly what it read before.

## API versioning rules

```
/api/v1/<resource>
```

| Route | Purpose |
|---|---|
| `/api/v1/insights` | Full analytics payload (Payload B) |
| `/api/v1/health` | Liveness — returns `{"status": "ok"}` |
| `/api/insights` | Legacy alias — kept permanently, same logic as `/api/v1/insights` |

**Simple rules:**

- All new routes start with `/api/v1/`. The version lives in the URL, not a
  header.
- `schema_version` appears in every payload, so consumers can double-check.
- `/api/insights` stays alive forever — nothing breaks for existing tooling.

**Breaking change (requires `/api/v2/`):**

- Removing a field
- Renaming a field
- Changing a value from a number to a string or vice versa
- Changing an array to an object or vice versa

**Not breaking (no version bump needed):**

- Adding a new optional field to an existing response
- Adding a brand new endpoint
- Changing values within the same type (e.g. a float that gets more precise)

## Mock FL output

`../artifacts/mock_fl_output.json` is a static stand-in for a full simulation run
(5 devices, 3 regions, 3 rounds, 3 split events). It is valid against the
Payload A schema — with one optional extension: a `round_history` array holding
the per-round reports (rounds 16–18, so the cumulative ε matches a full run)
that `load_mock()` needs to rebuild `fl_server.history`. It is consumed by
`cloud.aggregator.load_mock()` so the cloud pipeline and dashboard can be
tested without running `py simulate.py`:

```
py -c "from cloud.aggregator import load_mock, process_fleet; process_fleet(*load_mock())"
```