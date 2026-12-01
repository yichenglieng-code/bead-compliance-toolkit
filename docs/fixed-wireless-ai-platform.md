# Manufacturing Test Infrastructure for Fixed Wireless Equipment

**Platform design proposal · 30 November 2026**

The primary user is the factory engineering team bringing a base station or subscriber radio into volume production. When first-pass yield drops after a test software release, the team needs to know which units, stations, fixtures and test versions were involved. When a second product enters production, it should inherit that same release, measurement and investigation infrastructure. A rural ISP can later use a manufacturer-approved shipment record to trace a field issue back to a production cohort.

## A shift on the factory floor

Suppose a calibration step starts failing on two benches after a new recipe rolls out. Several radios pass on retry. A final-pass dashboard can hide the rework, while a raw failure count can make an entire lot look defective. The platform preserves every attempt and the exact configuration that produced it. An engineer can compare the same revision and lot across benches, inspect a reference unit on both fixtures, and send the relevant records to quality engineering. If the new recipe and lot arrived together, the evidence should flag the ambiguity and request a controlled retest. Quality engineering owns the disposition of units.

## What is shared across factories and product families

| Platform contract | Manufacturer contribution | Infrastructure responsibility |
| --- | --- | --- |
| **Station adapter** | A mapping from native station output to typed test steps, units and attempt IDs. | Capture equipment ID, hardware revision, lot, station, fixture, calibration reference, timestamps, measurements and limits. Preserve unknown fields as missing and record the source. |
| **Factory release manifest** | A versioned recipe, station software image, compatible hardware and limit set. | Track desired and actually acknowledged digests by station. Pin the active manifest at run start. Stage releases by station group and retain the last approved local version. |
| **Production history API** | Local unit identities and validated mappings across test, calibration and retest stages. | Reconstruct first attempts, distinct units and complete retest chains. Query by unit, lot, revision, station or release as of a stated cutoff. Expose missing station coverage. |
| **AI workload SDK** | Required features, a baseline, optional model artifact, evaluation data definition and output contract. | Provide immutable input snapshots, replay, comparison with the baseline, local shadow execution and result provenance. A recommendation references the exact units and attempts that support it. |
| **Shipment evidence export** | The fields a manufacturer approves for an equipment buyer. | Export a scoped unit or lot reference, applicable test version and completion status. The factory retains serial mappings, raw measurements, limits and proprietary recipes. |

**Factory runtime.** Existing testers keep controlling their instruments. An adapter records a completed attempt durably on site before acknowledging capture. A site collector forwards events to the manufacturer's cloud when connectivity permits. Key each event by site, station and capture ID so upload retries cannot inflate yield or cycle-time figures. Monitor spool capacity and signal incomplete coverage if a station cannot capture a run. Reconcile the central record against station sequence numbers after recovery. Run analytics outside the synchronous test cycle. The repository's [factory orchestration patterns](patterns/factory_test_orchestration.md) cover buffering and capture-time identity. [OpenHTF](https://github.com/google/openhtf) is a candidate source of station records.

## What runs on the platform

| Independent workload | Question for the factory | Comparison and outcome |
| --- | --- | --- |
| **Yield investigation** | Did first-pass failures cluster by fixture, recipe or hardware lot? Which bench or reference unit should an engineer retest first? | Compare model-assisted rankings with first-pass yield by product, station and recipe. Measure time to isolate a confirmed cause, cases unresolved and unnecessary retests. |
| **Test capacity planning** | Which step or bench is limiting output for next shift's planned product mix? | Use step start/end times, available benches, retests and planned mix. Compare predicted bottleneck and units per shift with the previous comparable shift. Report forecast error and error by product family. |

Both packages use the same station history, versioned snapshots and evaluation runner. Developers can introduce another workload without changing an adapter. First-pass yield counts distinct units passing their first completed attempt divided by all distinct units with a completed first attempt, within a declared product, route and time window. Report aborted and incomplete runs separately, alongside the denominator. Historical labels and later retest outcomes can score a prediction, but only records available at decision time may enter its features. Split evaluation by lot, station group and time as appropriate. A model is promoted only after the factory reviews held-out results and shadow performance. The released test recipe controls acceptance limits.

## How to prove value

1. **Demonstrate portability independently.** Generate equivalent station histories through an OpenHTF-based bench simulator and a second, differently structured station export. Include a base-station and a subscriber-radio test route, retests, mixed releases, delayed uploads and a disconnect/restart. Run both workloads against both adapters. Verify matching canonical counts, manifest lineage and comparable outputs, explicitly reporting unsupported capabilities. Publish the fixtures and the core diff required to add the second adapter and workload. These results establish behavior on controlled inputs.
2. **Measure the economic case.** Compare second-line integration with a competent team using existing station software, shared SQL and its release pipeline. Keep hardware, tasks and correctness checks fixed. Measure engineer-hours to onboard the second line, p95 station capture overhead, missing/duplicate attempts after recovery, and investigation time at comparable false escalations. For AI, compare against each workload's simple baseline. Report any negative findings.
3. **Establish transfer.** Seek an independent run on another line or product family. An actual manufacturer's measurements of retest hours, qualified units per shift or time to qualify a new line would support a production benefit. Evidence from an independent manufacturer would support wider applicability. An ISP's optional return or incident reference can test a factory-to-field association when lot identity, outcomes and exposure are available.

**U.S. relevance.** The direct beneficiaries are U.S. broadband equipment manufacturers and their production partners. Sharing station and release interfaces across products could reduce the engineering effort needed to bring new lines online. Earlier isolation of test problems could reduce unnecessary retest and improve availability of qualified radios for rural builds. Each step needs its own evidence, from measured factory improvement to shipment timing and downstream use.

**Status.** The repository already contains factory integration patterns, [an example factory export](../examples/synthetic_factory_export.csv) and [wireless field research](../research/wireless-reliability/README.md). The factory runtime, release manifest and AI workload SDK are proposed components. The existing [firmware rollout application](../research/wireless-reliability/rollout-design.md) illustrates a later field use of shared product information. The first milestone is an independently reproducible factory replay with two adapters and two workloads.
