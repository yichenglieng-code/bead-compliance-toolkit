# Production Test Transfer Platform for Fixed Wireless Radios

**Proposed open manufacturing infrastructure · 30 November 2026**

A manufacturer has a radio that passes its approved test process on line A. It needs a second line, a replacement fixture or a contract plant to build the same product. Before quality engineering accepts output from line B, it needs to know whether B measures the same units consistently, which changes require retesting and what evidence supports release. The proposed platform makes that handoff repeatable across products and factories. The first customer is a broadband equipment manufacturer's production engineering team.

## Why transfer matters

In its FY2025 Form 10-K, filed May 1, 2026, Cambium reported that capacity, yield and supply problems after moving production from Mexico to Thailand constrained its ability to meet customer demand. It also attributed weaker product revenue partly to lower demand. This is evidence of a transfer problem in the fixed wireless industry. The filing does not isolate RF testing as its cause or assign a dollar value to this platform. In the United States, Ericsson described its Texas facility preparing new radios for mass production, including final assembly and testing. Mediacom and Tarana separately announced planned use of fixed wireless equipment in RDOF-funded markets in four states. These records identify manufacturers and downstream users with a stake in qualified radio supply. [Cambium 10-K, Item 7](https://www.sec.gov/Archives/edgar/data/1738177/000119312526201759/cmbmf-20251231.htm) · [Ericsson's U.S. manufacturing account](https://www.ericsson.com/en/blog/2024/3/becoming_the_largest_5g_manufacturer_in_the_usa) · [Mediacom and Tarana announcement](https://taranawireless.com/mediacom-leverages-tarana-meets-rdof-requirements-expands-broadband-service/)

For U.S. equipment marketed under an FCC certification grant, the responsible party warrants that production units conform to the measured unit within the variation expected in quantity production and statistical testing. A manufacturer may use transfer records in its own quality process. The rule prescribes neither this platform nor a particular transfer test. The manufacturer retains release authority and the FCC equipment authorization process remains separate. [47 CFR § 2.931(a)](https://www.law.cornell.edu/cfr/text/47/2.931)

## The reusable platform

| Component | Interface and owner | What crosses the factory boundary |
| --- | --- | --- |
| Transfer package | Product engineering versions the hardware revision, approved recipe and limits, firmware digest, instrument capabilities, reference-device identifiers, operating conditions and equivalence margins. | A private manifest and a public schema. The receiving site can see which conditions it must match. |
| Station adapter and runtime | Each factory maps its native log to unit, attempt, test step, physical units, active versions, calibration validity, event time and capture ID. The runner spools locally and reconciles retries after reconnecting. | The authorized partner receives comparable paired results and coverage. Raw serial mappings and recipes stay with their owner. |
| Qualification workload | Quality engineering specifies the reference method, absolute and signed disagreement, uncertainty treatment, required operating points and conditions requiring more evidence. | A per-condition transfer report with source records, unresolved cases and a human sign-off. A stable key permits exact replay of each decision. |
| AI workload SDK | Model developers register a frozen feature snapshot, baseline, model version, operating limits and scorecard. One workload ranks informative retests. Another ranks possible fixture, recipe or product-lot explanations after a failed transfer. | An operator-approved recommendation with evidence IDs. Required release checks always run. The model can prioritize optional checks and abstain when labels or controls are insufficient. |

The two reference workflows are **qualifying a second line** and **requalifying an existing line after a change**. The same adapters, replay service and evidence API serve both. Independent equipment makers can publish adapters and test fixtures under their own brands. Contract manufacturers can reuse the runner while keeping customer-specific limits private. Start with one on-site process, an append-only event spool and immutable snapshots. Partition by site and station only when measured load warrants it. [Existing factory integration patterns](patterns/factory_test_orchestration.md) · [OpenHTF station framework](https://github.com/google/openhtf)

## First public check

Existing production testers already run RF measurements, and manufacturers can build transfer checks with scripts. NI, for example, describes production testing with digital and RF instrumentation and attention to test time. The proposed contribution is a portable handoff between the originating and receiving lines, including the exact approved configuration, evidence of agreement and an independently replayable decision. Benchmark that incremental contribution against a competent scripted transfer. [NI on radio-unit test](https://www.ni.com/en/solutions/semiconductor/wireless-infrastructure-development/radio-unit-test.html)

NIST and NTIA compared three RF channel-sounder systems with a vector network analyzer on six conducted-channel paths per system. We extracted the rounded reference and sounder readings from all 18 rows of Tables 5-3, 5-8 and 5-12 and reproduced the **18 reported absolute differences**, spanning **0.11 to 0.58 dB**. In the direct-pulse system, the mean signed difference was +0.15 dB while an individual path differed by 0.58 dB. A transfer report should preserve per-condition results and uncertainty even when a headline average looks small. This check exercises ingestion and arithmetic on published laboratory aggregates. The source has no factory release, defect or production-time labels. [NIST Technical Note 2076, pp. 26, 31, 38](https://doi.org/10.6028/NIST.TN.2076) · [Extracted pairs and published uncertainties](patterns/rf-reference-pairs.csv)

Reproduce from the repository root using Python 3.11 or later:

```python
import csv
from decimal import Decimal

with open("docs/patterns/rf-reference-pairs.csv", newline="") as source:
    rows = list(csv.DictReader(source))
errors = [abs(Decimal(row["sounder_db"]) - Decimal(row["reference_db"])) for row in rows]
assert len(rows) == 18
assert errors == [Decimal(row["published_absolute_difference_db"]) for row in rows]
print(len(rows), min(errors), max(errors))  # 18 0.11 0.58
```

## What would justify adoption

1. **Build independently.** Publish a versioned transfer package, two genuinely different station adapters, and a replay runner. On the same reference units and operating points, retain all attempts, simulate fixture offset, changed software and missing calibration, and retain negative cases. Publish the expected evidence for each case. Check that both workflows run across both adapters with no core changes. Record whether data came from a simulation, a physical bench or a production line.
2. **Test real radio hardware.** On two distinct bench configurations, randomize paired measurements of the same reference radios across days and include devices near the agreed limits. Freeze margins, required RF conditions and uncertainty rules before seeing the target results. Qualify a condition only when the prespecified interval fits inside the acceptable margin. Missing coverage or excess uncertainty requires review. Judge results against an independent reference method. A lab transfer validates this hardware and these conditions.
3. **Measure a manufacturing outcome.** Compare the platform to the factory's existing release procedure, shared scripts and manual qualification. Hold mandatory test scope, product and acceptance limits constant. Record engineer-hours and elapsed time to an independently signed transfer, missed non-equivalent conditions, unnecessary retests and the share left unresolved. To claim a speedup, require a time improvement and enough independent transfer cases to bound excess false acceptance within the quality team's prespecified tolerance. Report inconclusive results when samples are sparse. For the AI workload, run a separate paired comparison against a deterministic retest ranking.
4. **Establish reach.** Publish the schema, reference runners, interoperable examples and limitations so another manufacturer or independent lab can reproduce a transfer. An unrelated team's verified reuse, the measured effort to add a second product, and an actual improvement in time to qualification are stronger evidence of portability and value. Claims about customer deliveries need records connecting accepted lots to orders and delivery dates.

**Current status.** The public RF comparison and source records are available. Factory transfer time, AI advantage, commercial adoption and downstream delivery benefits remain unmeasured. The [earlier field rollout design](../research/wireless-reliability/rollout-design.md) describes an optional downstream use once a manufacturer shares an approved product reference.
