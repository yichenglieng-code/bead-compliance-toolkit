# Fixed Wireless AI Operations Platform

**Architecture proposal · 30 November 2026**

A U.S. broadband equipment manufacturer should be able to integrate a new radio family once. A rural internet service provider should then be able to run incident investigation, capacity forecasting, or a future application on that equipment, using data it keeps locally. A model developer should be able to deliver an improved model without asking each ISP to rebuild its telemetry pipeline.

The platform supplies device identity, network topology over time, reproducible datasets, model evaluation and local execution. Application authors supply the operational question, required inputs, baseline, model and outcome metric. The first architectural test is whether a second application and a second equipment adapter can each be added without editing the platform core.

## How the system fits together

```text
Equipment manufacturer                       Application or model developer
  adapter + factory manifest                   workload + baseline + model
                  \                            /
                   Versioned package catalog
                             |
                    ISP selects and pins packages
                             |
      Inside the ISP's network or its private cloud account
      Device and factory exports -> adapters -> local event store
                                            -> topology and feature snapshots
                                            -> workload runner -> evidence API
                                                       |
                                                ISP tools and staff
```

**Control plane.** Maintainers publish versioned contracts, approved package digests, compatibility ranges and public conformance fixtures. An ISP pins a release and controls promotion. Packages can be mirrored and imported offline. Public distribution carries code, models cleared for redistribution and test fixtures. Each operator retains its raw observations, device mappings, private models and case records.

**Operator data plane.** A single-host deployment starts with a local spool, SQLite for identity and run metadata, and immutable Parquet segments for observations and feature snapshots. Adapters acknowledge records after durable write. A replay uses both event time and arrival time to reconstruct what the operator could have known. Late data creates a new revision. If volume requires workers, partition by operator and site, keep shared-backhaul edges addressable across sites, and give live inference priority over historical replay.

## Contracts that let other teams extend it

| Interface | What a contributor provides | What the platform guarantees |
| --- | --- | --- |
| **Device Adapter** | Source schema, supported measurements, units, cadence and mapping from native records to typed events. | Validation, deduplication by operator/source/event ID, explicit missing capabilities and a compatibility report. |
| **Topology and Feature API** | Timestamped relationships from radio to sector and backhaul, plus a local mapping to hardware revision, factory test and active firmware when available. | A snapshot pinned to operator, event window, arrival cutoff and feature version. Unresolved identities, stale edges and coverage are visible to the caller. |
| **Workload SDK** | Required capabilities, feature specification, a baseline, optional model, resource budget, output type and evaluation metric. | The same input view for offline replay and live inference. Missing required inputs yield an explicit unsupported status. Each workload runs in an isolated process with bounded resources. |
| **Model Registry and Evidence API** | Model artifact and digest, training snapshot reference, license, evaluation results and supported hardware families. | Operator-local approval and rollback. Each result records the workload, model or rule, inputs, cutoff, coverage and evidence IDs. Consumers can retrieve the same run when investigating a recommendation. |

The proposed SDK has three calls at its boundary. `normalize(record)` emits typed events from an adapter. `snapshot(scope, window, known_at, capabilities)` returns an immutable reference with coverage and the versions of its inputs. `run(workload_ref, snapshot_ref, model_ref)` returns a result ID or a typed failure. Retries use a stable run key. A conflicting payload under an existing source event ID is quarantined for review. The operator assigns local device IDs, retains the mapping to serial numbers and grants each installed workload read access to its declared inputs.

**Integration choices.** Device adapters can map Broadband Forum Device:2 objects where the equipment exposes them. The existing toolkit's performance-test record can be referenced when a source satisfies its required fields. Sparse radio heartbeats use a separate observation type. An operator with an MLflow registry can bind a model version to a package digest. The platform owns the link between physical equipment, historical topology and the exact snapshot on which that model ran. [Broadband Forum device model](https://usp-data-models.broadband-forum.org/) · [Toolkit performance-test schema](../schemas/performance/v0/performance_test.schema.json) · [MLflow Model Registry](https://mlflow.org/docs/latest/registry/)

## How models reach operations

A developer materializes a frozen, point-in-time dataset and reserves whole sites, incidents or release families for evaluation. Training or fine-tuning can run in the operator's environment. The manifest records the training split, feature version and model digest. The same runner compares a candidate against a baseline on held-out data, then runs it in shadow mode on live traffic. An operator reviews accuracy, coverage, latency and resource use before promoting a version. Failed or timed-out inference records an unavailable result and uses the declared baseline when its inputs are valid. Switching back to a prior approved version preserves the record of both runs.

## Two independent applications

| Workload | Capabilities it requests | Output and test |
| --- | --- | --- |
| **Incident investigation** | Time-valid topology, heartbeats, service probes and link health. | Rank possible shared fault locations with supporting observations. Measure top-three recall and time to localization against independently labeled incidents. |
| **Capacity forecasting** | The same topology, sector utilization, active subscriber counts and historical busy-hour load. | Forecast next-day peak sector utilization with an interval. Compare absolute error and interval coverage against a seasonal baseline on held-out sites and weeks. |

These workloads share identity, snapshots, evaluation, deployment and evidence retrieval. Their labels, models and decision thresholds belong to their own packages. A manufacturer can add a **factory-to-field quality** workload that compares field outcomes across hardware revisions when a validated factory mapping exists. The previous [firmware rollout design](../research/wireless-reliability/rollout-design.md) is another prospective workload.

## What would establish platform value

1. **Prove reuse on one machine.** Implement two adapters for genuinely different source layouts and two independent workloads. Replay equivalent fixtures through all four adapter/workload combinations. Require equivalent canonical inputs and equivalent outputs within declared numerical tolerances. Register the second adapter and workload by package only. Omit a required measurement in a separate case and verify that it returns unsupported. Publish the fixtures, outputs and core diff. Controlled fixtures establish interface compatibility.
2. **Prove operating cost and reliability.** Compare the same two applications built with separate ingestion pipelines against the shared runtime. Publish hours and files changed for the second integration, machine specification, peak memory, throughput and p95 ingestion-to-result latency. Sweep devices per sector, synchronized heartbeat bursts and overlapping jobs. Restart with records in flight and replay duplicates, late arrivals and a disconnected catalog. Check committed event counts, result revisions and continued local operation.
3. **Prove transfer to U.S. networks.** Start with the [public data catalog](../research/wireless-reliability/data-library/README.md) and [existing field benchmarks](../research/wireless-reliability/field-studies/README.md), respecting each source's capability and license limits. Seek independently reproduced results on a second equipment family and a second operator. Track integration hours, workloads reused and the workload's field outcome, such as time to localize a confirmed incident. Report operator deployments and observed outcomes separately from laboratory results.

The adoption path runs through manufacturers distributing tested adapters with their equipment and ISPs installing the workloads they need. One indication of the U.S. audience is the October 2026 Texas BEAD award list, which includes 40,829 fixed wireless serviceable locations across 25 projects and five subgrantee entities. These figures describe the deployment opportunity. Actual platform reach would be evidenced by independent integrations and operational use. [Texas award records](https://comptroller.texas.gov/programs/broadband/funding/bead/) · [Count method and source workbooks](../research/wireless-reliability/rollout-design.md#existing-evidence-and-potential-reach)

**Implementation status.** The repository contains a performance-test schema, public data tooling and research predictors. The adapter SDK, shared runtime, package catalog and model lifecycle described here are proposed components. The initial engineering deliverable is the four-way portability test in step 1.
