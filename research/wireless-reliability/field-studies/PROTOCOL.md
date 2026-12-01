# Two operational wireless-network tests

Freeze this protocol before opening test scores. Both questions concern future observations on the same deployments. They do not establish a causal effect of software or user load.

## Buffalo residential wireless

At each source-clock hour and serving eNodeB, identify each reporting CPE's median RSRP over the previous 24 clock hours on that station. Require 12 valid previous hours, an immediately preceding reading, and physical-range finite RSRP between −160 and −30 dBm. A station-hour enters the study when there are at least four eligible CPEs and the worst current drop is at least 3 dB below that device's historical median. Use that device as the focal alert, with a stable identifier tie-break. The other eligible CPEs are its fixed peer cohort.

Predict whether at least two and at least one third of those peers will be at least 3 dB below their respective frozen references exactly one hour later. A peer that changes station or stops reporting has an unknown outcome. If known readings cannot decide the label even under best and worst missing-peer outcomes, exclude it from scoring and report how many were excluded. A positive label means shared radio weakening. A negative label means the shared threshold was not met.

Baselines include training prevalence, a trained model with just the focal device's signal history and time of day, and a calibrated rule using the current proportion of weakened peers. The full model sees the focal features plus historical peer count, fraction weakened, median/dispersion of signed drops and their recent changes. Compare the full model with the strongest validation baseline and separately show the focal-only result.

## Slovak commercial LTE load

Use the full LTE 2100 MHz table in the first published archive. Within each eligible station/sector, define high utilization as next-interval resource-block utilization strictly exceeding the training 90th percentile. Require 100 training readings, an exact 15-minute preceding and following interval, valid current and prior utilization, and finite nonnegative current user counts. Use a conservative baseline from time of day and current/prior resource utilization, plus a calibrated current-high rule and training prevalence. The full model adds current connected, active downlink and peak active downlink user counts. This forecasts high resource use, not subscriber speed.

## Common scoring

Split whole source-clock dates chronologically 60/20/20. The target must fall in the same split as the forecast. Past measurements can cross a boundary, future features cannot. All coverage-based filters are applied without looking at model decisions. Buffalo excludes indeterminate labels and reports their count. For Slovakia exclude and count duplicate sector timestamps and gaps rather than bridging them.

Train on the first segment only. Select baseline and full models on the middle segment by Brier loss (mean squared probability error). Candidate families for each feature model are standardized L2 logistic regression (C=1) and histogram gradient boosting (100 iterations, 15 leaves, learning rate .05, minimum 30 samples per leaf, L2=2, no early stopping). Fit a one-dimensional logistic regression for each simple rule. Freeze model choices, validation-set 90th-percentile alert thresholds and held-out probabilities before scoring. Score all eligible examples with no post-test refit. Give prevalence, average precision, realized precision/recall, and counts at the frozen alert thresholds. Compute paired 95% intervals for the difference in Brier loss by resampling whole seven-day blocks from the held-out interval (4,000 draws, fixed seed). A positive interval favors the full model; fewer than eight blocks warrants descriptive interpretation. No pooling across countries, networks or endpoints. Publish week-level summaries only.
