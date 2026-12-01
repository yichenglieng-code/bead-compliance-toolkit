# Measured downlink admission benchmark

## Evaluation protocol

This protocol was written before computing this experiment's scores and is published alongside the results. It reserves additional ColO-RAN recordings outside the earlier repository benchmark. The development archive and general experiment design were already known. The configuration and session holdout is retrospective. Recording dates overlap across splits, and some calibration traces postdate the test recordings. A future-deployment forecast would require a chronological evaluation.

- **Decision.** At the end of a 30-second window, accept a proposed load target if the predicted lower estimate of the next window's aggregate delivered downlink throughput reaches the target. The target is the median training outcome. It represents a synthetic service request in the range of this testbed.
- **Observations.** Sum six users' mean delivered downlink Mbps in each aligned 30-second window. Each user must have at least 60 finite observations spanning at least 20 seconds. Only consecutive complete windows form a pair. Count one decision per cell and time, regardless of the number of devices. Use the previous benchmark's group boundaries and quality criteria.
- **Fixed split.** For all three schedulers, fit using allocations 0, 8, 16 and 24 in repetition 1, and calibrate on the same allocations in repetition 5. Use all seven stations where complete. Evaluate on allocations 2, 10, 18 and 26 in repetition 3, stations 2 and 6, for all three schedulers. Neither these allocation/repetition combinations nor these test files occur in the earlier benchmark manifest. Stations recur across splits.
- **Comparison.** The baseline predicts current aggregate delivered throughput. The proposed standardized ridge model (penalty 10) uses six users' current mean, 10th percentile, standard deviation, mean channel quality and early-to-late throughput change, plus the aggregate current mean. Both receive their own additive correction, the empirical lower tenth percentile of calibration errors (observed minus predicted, NumPy lower order statistic). The method has no test-time fitting.
- **Scoring.** Report admission coverage (accepted / all episodes), false-safe risk (below target / accepted), successful admissions and false-safe count. Also show both methods by scheduler/allocation group. Predeclared improvement requires higher coverage with equal or lower false-safe risk, or lower risk with equal or higher coverage. If neither method accepts an episode, risk is undefined. Do not treat adjacent episodes or stations from the same session as independent.
- **Limits.** Measured delivered throughput depends on offered traffic and does not reveal maximum radio capacity. The dataset has six emulated LTE users per cell under Rome propagation, with no US household additions, backhaul costs, uplink admission test, time-of-day demand model or new connections. An accepted decision is an offline classification. These predictions cannot certify the planning tool's capacity intervals or actual subscriber outcomes.

## Data and reproduction

The WiNES Lab supplied the traces for Polese et al., *ColO-RAN: Developing Machine Learning-based xApps for Open RAN Closed-loop Control on Programmable Experimental Platforms*. Data are addressed at revision `bd86629d07d5fbfb778ebe3afd9d0b05e5191c6b`. The script fetches the declared paths on request, checks cached development files against the repository manifest, and reports a content digest for the reserved test set. Missing files are recorded and incomplete stations are excluded. Results contain aggregate counts only. [Upstream data and GPL-3.0 license](https://github.com/wineslab/colosseum-oran-coloran-dataset/tree/bd86629d07d5fbfb778ebe3afd9d0b05e5191c6b)

Run from the repository root with Python 3.11 and curl. The first run downloads the traces to the external cache. Later runs can omit `--fetch`.

```sh
python3.11 -m venv /tmp/coloran-admission-env
/tmp/coloran-admission-env/bin/python -m pip install -r research/wireless-reliability/requirements.txt
benchmark=research/wireless-reliability/site-planning/capacity-benchmark
/tmp/coloran-admission-env/bin/python -m unittest discover -s "$benchmark" -v
/tmp/coloran-admission-env/bin/python "$benchmark/benchmark.py" /tmp/coloran-admission-cache --fetch --output /tmp/coloran-results.json
cmp /tmp/coloran-results.json "$benchmark/results.json"
```

## Results

The model missed the predeclared improvement criterion. It accepted two more windows and made one additional false-safe decision. The calibrated persistence baseline had the lower false-safe rate.

| Method | Accepted / 375 | Coverage | Met target when accepted | Below target when accepted | False-safe risk |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calibrated persistence | 180 | 48.00% | 173 | 7 | 3.89% |
| Calibrated multi-device ridge | 182 | 48.53% | 174 | 8 | 4.40% |

The target was 3.720822 Mbps in aggregate across six users. There were 1,181 fitting episodes, 1,010 calibration episodes and 375 evaluation episodes, of which 185 met the target. The reserved evaluation set contributed 23 station-sessions across 12 scheduler/allocation combinations. One of 144 candidate test files was missing, excluding its station-session. For allocation 18, both methods rejected every episode across all schedulers. For allocation 26, ridge accepted one episode, which fell below target, and persistence accepted none. [Full counts and source fingerprints](results.json)
