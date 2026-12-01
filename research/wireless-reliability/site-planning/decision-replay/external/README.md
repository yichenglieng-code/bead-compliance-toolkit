# Can an interim milestone prioritize later deployment checks?

A historical, non-Wisconsin comparison uses the federal **CAF Phase II Auction**, a predecessor to RDOF. The decision is which 10 carrier service areas to review for deployment follow-up. Its outcome is an arithmetic shortfall in later public carrier-certified location totals. It measures review targeting, with no cost-savings or regulatory-default label.

| Information available at the decision date | Later reported shortfall among flagged | Later reported shortfall among unflagged | Expected hits at same random review budget |
| --- | ---: | ---: | ---: |
| USAC classified the area's 2022 interim milestone as noncompliant | 6 / 10 | 37 / 180 | 2.26 / 10 |
| Same rule, later shortfall strictly greater than 5% of the published location obligation | 6 / 10 | 24 / 180 | 1.58 / 10 |
| Among officially compliant areas only, another state under the same holding company had an interim noncompliance flag | 0 / 4 | 37 / 176 | 0.82 / 4 |

The existing warning identifies 6 of the 43 later shortfalls (14.0% recall) and misses 37. Four flagged service areas meet or exceed their later published count. The cross-state extension adds four follow-ups and zero additional shortfalls. The first rule uses information USAC itself published; it cannot establish an agency oversight. The second result provides no basis for expanding reviews by corporate affiliation alone.

## What was knowable

* **Features.** The [USAC 2022 milestone workbook](https://www.usac.org/wp-content/uploads/high-cost/documents/Compliance/2022-Fixed-Location-Milestone-Report.xlsx) lists interim status, state, study area code (SAC), speed tier and holding company. The current file's HTTP modification header is March 12, 2024. More importantly, the [September 2, 2024 archive capture](https://web.archive.org/web/20240902174533id_/https://www.usac.org/wp-content/uploads/high-cost/documents/Compliance/2022-Fixed-Location-Milestone-Report.xlsx) has the same payload SHA-1 (base 32) as the primary workbook, `C3GIK4FXOBM5YZEGBHZM6E2EE7MZYQPA`. The replay uses the capture date as its information cutoff; the rule was evaluated retrospectively, not deployed in 2024.
* **Cohort.** All 198 national CAF II Auction 40% interim rows were taken from the archived report. Four Wisconsin units were excluded to keep this external to the Wisconsin case. Four of the remaining 194 have no later matching state/SAC/speed-tier row and are retained as missing. All four had earlier compliant status. The 190 matched rows represent 45 states. The outcome dataset contains 22 additional out-of-Wisconsin rows with no matching archived unit and these do not enter the cohort. A study area is a carrier's regulated service area, not a census block, construction project, unique firm or physical network site.
* **Comparison rule.** A published status beginning “Non-compliant” triggers the first rule. The cross-state rule uses an exact holding-company name match in a different state inside the archived cohort. Missing matches are not reidentified using later names. Neither rule reads any 2025 field. Equal-budget random expectation is the number of reviews times the observed event rate in the rule's eligible cohort; it is an analytical baseline, not actual agency policy. Shared owners and changes in obligations preclude simple independence or causal interpretations.
* **Outcome.** The [USAC speed-tier dataset](https://opendata.usac.org/d/99nv-p7fk) contains the `2025` filing-year observations, certified by March 6, 2026 per its metadata. The [August 7, 2026 glossary](https://opendata.usac.org/api/views/99nv-p7fk/files/4710d6c4-8848-4a77-a982-e5a7a081e60c?download=true) defines the later obligation and cumulative certified count. The 216 returned national CAF II Auction rows carry 100% milestones. A shortfall means the later cumulative count was below the *same row's later* obligation. This is not a verified ultimate default; support adjustments, waivers, transfers, tier substitution, forbearance and other accounting or policy facts can matter. A filing year is not a date of construction, discovery or agency action.

## Reproduce

Python 3.11 or newer, standard library. From this directory:

```sh
python3 replay_usac.py --check
```

The default run regenerates `results.json` and `adjudication.csv`. The two small source projections contain only the identifying, rule and outcome fields. The adjudication file includes missing outcomes with blank values, so that a missing later match cannot be counted as a success. To rebuild those projections using the pinned originals, run:

```sh
curl -fsSL 'https://www.usac.org/wp-content/uploads/high-cost/documents/Compliance/2022-Fixed-Location-Milestone-Report.xlsx' -o historic.xlsx
curl -fsSL 'https://opendata.usac.org/resource/99nv-p7fk.csv?%24where=fund%3D%27CAF+II+Auc%27+AND+filing_year%3D%272025%27&%24limit=50000&%24order=study_area_code%2Cobligated_speed_tier' -o filing.csv
python3 replay_usac.py --import-sources historic.xlsx filing.csv
python3 replay_usac.py --check
```

Both upstream byte hashes are verified on import; revisions to the live outcome query will cause a digest mismatch. Use the committed projections for the original replay and analytically review a changed upstream release before importing it as a new vintage.
