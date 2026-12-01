# Planning rural fixed wireless capacity under a public budget

**Decision.** An ISP has funding to connect a defined set of rural addresses. Which sectors can take new customers on existing equipment, which need an upgrade first, and where is there too little evidence to proceed? The planner compares priced alternatives that protect existing customers at peak load. The public outcome is the number of previously underserved or unserved households that actually receive reliable service for the money spent.

## What the public evidence changes

**Historical validation.** Reviewing 5,280 of 52,809 original FCC bids by lowest subsidy per planned location selected 247 of 650 areas named in four later default notices. Reviewing the same number by largest award selected 28, but captured a larger amount of nominal support. In Wisconsin BEAD the first rule found one later termination and the second found two. [Full historical replay, portable review queue and comparison limits](decision-replay/README.md)

| Decision | Evidence | Use in planning |
| --- | --- | --- |
| What happens if the lowest-priced provider cannot deliver? | Wisconsin cancelled Country Wireless’s conditional award of $1,017,730 after a participation condition went unmet. It approved $9,484,294 to cover the same 1,085 locations with three fiber projects and one satellite project. | The $8,466,564 increase in approved funding measures the exposure in this specific case. The planner requires an executable offer and a document reference before including its price. The cancelled award cannot establish achievable savings. [PSC replacement decision, p. 1](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=594514) · [Award comparison](public-payments/README.md#historical-bead-comparisons-in-wisconsin) |
| Can the June Wisconsin award be treated as money paid? | On November 3 the Wisconsin PSC terminated agreements covering six fixed-wireless projects originally awarded **$6,071,590 for 4,772 planned locations**. Its letter records zero disbursements. Six recipient reports also record zero cumulative award and match spending through September 30. One project ID is duplicated in the letter; the two names and amounts are distinct and match separate workbook rows. | Flag these six agreements before using a June budget. A new award or reallocation needs its own record. The other projects and households' present connectivity are outside the letter's scope. [PSC decision, pp. 1–2](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=617220) · [Row-level reconciliation and source hashes](wi_contracts_2026-11-03.json) |
| Can actual public payments be verified independently of an award? | For a separate Wisconsin **RDOF** study area, 40 monthly USAC payment records reconcile to $298,112.43 through 2025. Public deployment sources report different counts (227 and 27); neither provides subscription, bill or quality records. | Keep the amount and reporting vintage. Leave verified household outcomes and BEAD payments unresolved. [Payment check and offline inputs](public-payments/README.md) |
| Should the AI model authorize more load? | In 375 held-out lab decisions a calibrated baseline admitted 180 windows, with 7 below target. The model admitted 182, with 8 below target. | Keep the baseline as the research comparator. Neither model qualifies a field sector to take additional families. Measurements cover aggregate downlink in a six-device testbed. [Protocol and results](capacity-benchmark/README.md) |
| Do the alternative quotes buy equivalent service? | The planner locks the **exact addresses**, speed, latency, uptime, total retail price ceiling, delivery deadline and service term. It requires confirmation that each quote covers the public cost for the full term. If the baseline fails a constraint or lacks evidence, the difference stays blank. | In the synthetic example, quotes for the same four addresses over an illustrative 120 months are $196,000 and $144,000. Actual public savings remain unmeasured. [Example inputs](same_service_example.json) |

For the decision letter, join on unique project name **and** award amount and display both printed IDs. Brown Oconto Kewaunee is W003 in the workbook; the termination letter prints W013 for both it and Manitowoc Sheboygan. The state explicitly cites the missing performance bond as the reason for termination. This example tests the accounting pipeline and does not attribute the termination to wireless capacity or to use of the platform.

## Run the reference implementation

For a real quote comparison, an engineer records the applicable signed quote and authorization in `offer_evidence_ref`, confirms the offer is executable on the decision date, and verifies that the quoted public share includes installation, lease, maintenance, remediation and platform costs as applicable over the promised term. The planner checks the recorded status and reference; authenticating the underlying documents is the reviewer's responsibility.

From this directory, run the following with Python 3.11 or newer. Each command-line tool produces JSON. The first group uses only the standard library.

```sh
curl -fL 'https://psc.wi.gov/Documents/broadband/BEADAwardSummary%28June%2017%2c%202026%29.xlsx' -o /tmp/wi-bead-2026-06-17.xlsx
python3 wi_awards.py /tmp/wi-bead-2026-06-17.xlsx
python3 plan.py example.json
python3 plan.py same_service_example.json
python3 verify_outcomes.py outcomes_example.json
python3 public-payments/verify.py
python3 -m unittest discover -s . -p 'test_*.py'
```

To verify the Wisconsin decision directly against the seven signed or filed source PDFs, use the pinned text extractor. `--fetch` fills a local cache through curl; later offline runs omit it. Both the workbook and the PDFs are checked against their recorded hashes before parsing.

```sh
python3.11 -m venv /tmp/wi-psc-docs-env
/tmp/wi-psc-docs-env/bin/python -m pip install pypdf==6.1.3
/tmp/wi-psc-docs-env/bin/python wi_contracts.py /tmp/wi-bead-2026-06-17.xlsx /tmp/wi-psc-docs --fetch > /tmp/wi-contracts.json
cmp /tmp/wi-contracts.json wi_contracts_2026-11-03.json
```

| Stage | Input and observed result |
| --- | --- |
| Public award data | Wisconsin's June 17, 2026 project rows list 19 fixed-wireless projects, 16,119 planned locations and $18,942,544 in awards. The recipient summary agrees on the count but reports $46,007 less in awards and $15,340 less in committed match. The tool returns both totals, a source hash and nulls for actual spending and connections. The difference traces to the Bayfield Wireless rows; a separate state project workbook supports the project-level amounts. [State index](https://psc.wi.gov/Pages/ServiceType/Broadband/GrantBEAD.aspx) · [Approved project data](https://psc.wi.gov/Documents/broadband/ApprovedBEADAwardData%28June%2017%2c2026%29.xlsx) |
| Engineering decision, synthetic | With a $1,700 ceiling and three sectors sharing one backhaul, the lowest-quoted-cost-per-address rule chooses seven addresses for $1,050. Joint planning chooses an east-sector upgrade and a west-sector connection batch, ten addresses for $1,620. The extra three cost $570. Both plans reserve existing traffic. Spending per planned address is higher in the ten-address plan. |
| Financial verification, separate synthetic fixture | Two groups each record two verified new activations. One group has one household with full-year evidence and one still in follow-up. The other has one failure and one unknown. Net recorded public payments are $800,000 and $900,000. These fixtures exercise different parts of the workflow and do not constitute an intervention study. |

The workbook snapshot SHA-256 is `021e66f05e69921209975a9bc0b0446b8a8393d721e414f994eec9cf209f3c55`. Start with the two JSON examples when adapting private records. The planner assumes disjoint, individually screened candidate batches, whole-dollar public quotes and integer Mbps. Set `minimum_new_addresses` for due sector obligations. Its output includes the input fingerprint. The verifier's initial cohort consists of residential premises recorded as previously unserved. Each group has a frozen roster and the same full 12-calendar-month service window. Late activations remain in follow-up. Report outcomes for previously underserved households in a separately defined cohort. The service thresholds in the example are illustrative evaluation settings.

## Who uses it

| User | Input | Decision or evidence returned |
| --- | --- | --- |
| Equipment manufacturer's test engineer | Hardware and firmware versions, calibration records and load tests with several terminals active per sector | A versioned operating range for each tested combination, including where the evidence runs out |
| ISP network planner | The eligible address list, address-to-sector assignment, existing peak load, shared backhaul, installed equipment and comparable quotes | A recommended connection batch or upgrade per sector, expected new serviceable addresses, public cost and assumptions to verify |
| State broadband office or municipal grantee | Approved project scope, payment and refund ledger, provider activation records, price and service-quality evidence | A reconciled count of qualified new households per $1 million actually paid, plus failures and missing evidence |

## How a decision is made

1. **Freeze the footprint and service promise.** Use the same eligible addresses, buildout obligations, deadlines, retail price ceiling and required service quality for both plans. De-duplicate addresses served by multiple sectors. Qualify the individual radio paths, including signal, terrain and installation feasibility. Preserve hard-to-serve locations in the plan and track them separately if delivery is deferred. Public award tables establish planned scope and budget. Sector assignments, quotes and last-mile telemetry usually come from the operator.
2. **Measure the busy hour.** The factory varies device count, radio conditions, traffic mix and firmware. The ISP then calibrates those measurements against active sectors, including both directions, shared backhaul, latency and outage history. Record a conservative capacity range by equipment configuration and a peak-demand reservation for existing and new customers. Use observed concurrency for demand; a subscriber's advertised speed alone does not specify their simultaneous load. New configurations and weak evidence go back for measurement.
3. **Compare actionable alternatives.** For each sector, quote keeping the present network, connecting a batch on existing equipment, or upgrading and connecting a batch. Include incremental equipment, installation and the applicable public share. Evaluate all sectors sharing a backhaul together. Maximize additional feasible addresses within the public budget, then minimize the quoted public cost for that count. An engineer reviews interference, site eligibility, latency and availability before deployment. The reference solver exhaustively checks a small group; a larger rollout can use a mixed-integer solver checked against these small exact results.
4. **Give AI a testable job.** Forecast the conservative busy-hour capacity and flag cases where the model is extrapolating past observed hardware, loads or sites. Compare it with the operator's fixed headroom rule on later weeks and previously unseen sites. Score the share of unsafe admissions and the number of safe addresses admitted at the same risk limit. A read-only assistant can answer “why was this sector held?” by citing input measurements, quote versions and binding constraints. Capacity forecasts and natural-language queries are proposed components. The reference planner accepts measured or otherwise documented bounds directly.
5. **Follow the money to the household.** In the operator's environment, carry the plan revision into the work order and connect the project and sector to a locally pseudonymized premises ID. Keep award commitments, actual public disbursements net of refunds, operator contributions and retail bills in separate fields. Freeze cohort membership and follow-up dates. Count a new residential customer once when activation, ongoing service quality and the agreed price have been verified for the full observation window. Show missing months and customers still being followed. Keep household identifiers and raw billing data local.

## How to establish public value

Before installation, save the operator's normal engineering plan and quotes. In a field evaluation, allocate comparable groups that do not share backhaul to the two planning methods; a randomized rollout order among equally ready groups is an option when all service commitments remain achievable. Match terrain, density, initial coverage, take-up opportunity, retail tier and project timing. Record overrides and keep all assigned groups in the comparison. Set the same follow-up horizon for both groups.

| Question | Calculation and evidence |
| --- | --- |
| Did the same public budget deliver more reliable connections? | Count distinct newly connected households meeting the price and performance criteria for 12 months in each arm. Show the counts, missing follow-up, actual public spend and confirmed households per $1 million. Check the prior customers' peak service and outage time as a guardrail. |
| Did government actually spend less for equivalent service? | Compare reconciled net public payments after equivalent scope, equivalent quality, observation time and project closeout. Include later reimbursements and the public share of platform and remediation costs. Provider operating savings, an unspent authorization and a cheaper quote have separate interpretations. |
| Did households pay less? | Compare total household bills for equivalent service, including equipment and mandatory fees. Treat changes in provider cost as a separate outcome. |

The first independent milestone is a repeatable decision with explicit missing inputs. A retrospective evaluation tests whether the recommendation would have been feasible. A prospective comparison with activations, performance and closed payment records is the milestone for a taxpayer-impact claim. A second ISP or equipment vendor should be able to run the same interfaces on its own data.

The project builds on the [factory test transfer design](../../../docs/fixed-wireless-ai-platform.md) for hardware provenance and the [existing radio benchmarks](../README.md) for model evaluation. The current benchmarks cover short-horizon radio predictions and have mixed results across holdouts. Public award totals and radio research traces describe different populations and cannot be joined to recover household outcomes. [GAO broadband deployment study](https://files.gao.gov/reports/GAO-26-107725/index.html)
