# Wireless reliability benchmark

The [manufacturing infrastructure proposal](../../docs/fixed-wireless-ai-platform.md) starts on the factory floor. The studies below concern downstream network behavior. Manufacturing evaluation requires station or production records.

For the investment decision, see [Planning rural fixed wireless capacity under a public budget](site-planning/README.md). It includes a state award-data check, a sector planner and a 12-month household outcome verifier.

This experiment tests whether the other devices on a base station help forecast its next 30 seconds of mean downlink throughput. A separate, prespecified primary experiment asks whether three early tests predict the later risk of a low-throughput release. Both results are included.

## Test results

| Question | Test population | Comparator | Candidate | Outcome |
| --- | --- | ---: | ---: | --- |
| Next 30-second cell mean, both station and repetition held out | 11 ColO-RAN experiments, 19 station sessions, 310 cell windows | 0.06062 Mbps MAE, previous cell mean | 0.04155 Mbps MAE | 31.5% lower error, 8 of 11 experiments won |
| Same test, focal-device ablation | Same 11 experiments and windows | 0.26244 Mbps MAE, focal device only | 0.04155 Mbps MAE | 84.2% lower error with peer inputs |
| Release risk, prespecified primary endpoint | 15 unseen software versions, 287 later tests, 3 low results across 2 versions | 1.51 percentage points MAE, channel-corrected baseline | 7.56 percentage points MAE | Missed the 15% improvement gate |
| Gateway investigation | One previously published GuifiSants outage | Two-sample heartbeat rule flagged the gateway at +18 min | Best gateway rank was 6 | No top-three localization |
| Decision to pause a rollout | 8 underlying ColO-RAN experiments, 288 benign and 192 harmful synthetic replays | Fleet contrast, 11 false pauses and 9 misses | Within-station contrast, 8 false pauses and 17 misses | Misses increased at the calibrated operating points |

The next-30-second gain over the last cell mean was 0.01907 Mbps, with a 95% paired experiment-bootstrap interval of 0.00947 to 0.02801 Mbps. The same comparison on new repetitions at previously seen stations had a 1.8% point estimate and a gain interval that crossed zero. Unseen stations in previously seen experiment sessions showed a 36.3% reduction. This study covers one emulated urban RAN. A production rural ISP, different hardware, larger fan-out and actual customer outage minutes require external validation. Extra 90- and 150-second trailing-mean baselines are a post-hoc sensitivity analysis.

## Field validation

The [residential wireless field study and alert tool](field-studies/README.md) extends the work to hourly CPE readings from Buffalo and 15-minute sector load in a Slovak commercial LTE network.

The [proposed firmware rollout design](rollout-design.md) describes how operators could compare pilot and control devices, when the tool should request more evidence, and how to test whether an AI model improves the decision to hold the next batch.

## Data for follow-up studies

The [public data catalog with a Chinese quick start](data-library/README.md) covers household CPE telemetry, commercial sector load, labeled testbed faults and broadband measurements. It includes source links, access conditions and a verified download manifest.

## Run the predictor

The exported ridge model uses six terminals observed on the same base station during the same completed 30-second interval. Choose one focal terminal using the zero-based index. For each terminal supply mean downlink Mbps, its 10th percentile, its population standard deviation, mean CQI, and the difference between the mean of its last 20 and first 20 throughput samples (Mbps). The experiment requires at least 60 valid samples spanning at least 20 seconds per terminal. This sampling rate differs from a device heartbeat every few minutes. All six focal choices are scored separately against the same future cell mean and then averaged at the station level. The inference script uses the Python standard library.

```sh
cd research/wireless-reliability
python3 predict.py results/example_window.json
```

## Reproduce the test

From this directory use CPython 3.11, curl and the pinned dependencies. Keep the downloaded inputs and the new results outside the tracked directories. The download contains approximately 300 MB of data from the fixed upstream versions. The runner verifies input hashes, freezes release predictions, checks them against the archived predictions, scores the held-out versions and produces the cell, field and rollout outputs. Every held-out cell prediction is checked against the portable model. On different BLAS libraries numerical results may differ in the final digits.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py --cache ./cache --output ./run-output
```

For the release endpoint we held whole versions out chronologically, excluded two previously published worked examples, and used the calibration set to select among the historical mean, load/channel-matched risk and an adaptation of the paper's environment-corrected random-forest residual approach. The adapted baseline forecasts future risk using releases with similar early residuals. It is not the original paper's production system. The candidate is regularized logistic regression on first-day load, radio quality and throughput efficiency. The portable cell model is a separate fixed ridge regression; peer dispersion, range, cell mean and change over the window characterize the cell.

The cell sample uses 24 fixed experiment folders, three scheduler settings, four allocations and two repetitions. Only complete six-terminal station sessions and consecutive windows qualify. Training uses five stations in repetition 1. The headline joint test holds out stations 6 and 7 and repetition 5 together. Clustering at experiment level avoids counting repeated targets from six focal terminals as independent replications. The interval describes these experimental configurations.

## Inspect the evidence

- [Protocol and scoring rules](protocol.md), [source manifest](input_hashes.json) and [original release split](release_split.json).
- [First release forecast lock](audit/first_release_lock.json) and [archived script](audit/release_v1.py.txt). The reader-facing implementation was reformatted after scoring. The rerun checks against the same pre-score predictions.
- [Release predictions and observed fractions](results/release_test.csv), [release metrics](results/release_summary.json) and [pre-score predictions](results/release_forecasts.csv).
- [Cell predictors by experiment](results/topology_experiments.csv), [all cell predictions](results/topology_predictions.csv), [grouped effect estimates](results/topology_summary.json), [longer-history sensitivity](results/history_summary.json) and [exported model](results/cell_model.json).
- [Field investigation timeline](results/field_replay.csv) and [field summary](results/field_summary.json). The published event was known in advance.
- [Rollout decisions](results/rollout_test.csv) and [operating points](results/rollout_summary.json). Trials sharing a base experiment are grouped, and all three rules use the same telemetry and missing-data cutoff. Both selected rules first detected the harmful replays they caught at a median of 30 seconds. The synthetic device impairments have known causes by construction.

## Public data and attribution

- R. Shirkhani, R. Prasad, L. Bonati, T. Melodia and M. Polese, *RANalyzer: Automated Continuous RAN Software Evaluation and Regression Analysis*. The processed file is used to derive a release split, prediction table and summary statistics. [Dataset and CC BY 4.0 license](https://github.com/wineslab/RANalyzer-Dataset/tree/32253c890fd05761c7fa205428c2571554f8bd6c) · [Paper](https://arxiv.org/html/2604.23153v1)
- M. Polese, L. Bonati, S. D’Oro, S. Basagni and T. Melodia, *ColO-RAN: Developing Machine Learning-based xApps for Open RAN Closed-loop Control on Programmable Experimental Platforms*. The fixed Colosseum repository provides the WiNES Lab radio traces under its GPL-3.0 license. The forecast tables include derived observations, and the scenario replay adds synthetic changes. [Dataset and upstream license](https://github.com/wineslab/colosseum-oran-coloran-dataset/tree/bd86629d07d5fbfb778ebe3afd9d0b05e5191c6b) · [Experimental setting](https://openrangym.com/datasets/colosseum-coloran-dataset)
- GuifiSants wireless community network dataset v1.2 (CC0). The prior-day graph and heartbeat records are used to derive the replay timeline. [Harvard Dataverse dataset](https://doi.org/10.7910/DVN/NKTFZM) · [Published event description](https://doi.org/10.1016/j.dib.2023.109342)
