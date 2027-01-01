# Paired follow-up protocol

Freeze this design before examining seeds 56–60. Compare all rules on the same drives with the original 80/40/60/60 split. Reproduce the previous four-policy experiment where relevant. Retain every seed. No threshold selection on the two evaluation splits.

## Existing inputs

Measure a sustained offset separately for each layer. For each of nine overlapping intervals from the last three seconds, compare the integrated acceleration to the speed change. Average the signed residuals before taking the magnitude. This limits endpoint noise without treating highly correlated observations as independent. Require the original eligibility checks. The alert cutoff is the higher of a layer floor (CAN 0.65, radio 0.27 m/s²) and the upper 97.5th empirical percentile on complete benign calibration windows. Keep automatic clearing restricted to windows cleared under the old selective rule. Leave ambiguous cases unresolved. Use the original fixed and selective thresholds unchanged as baselines.

## Extra observation experiment

Simulate a separate sender-side readout of each sensor before communication. A fault or gradual sensor bias also affects that readout. A post-sensor discrepancy affects the delivered measurement alone. The measurement is noisy and occasionally unavailable. This is an explicit extra assumption, not information recoverable from the original inputs. Compare late paired accelerations using only matched timestamps received by the deadline. Use a 0.25 m/s² floor and the 97.5th percentile of benign calibration discrepancies per layer. When instrumentation is missing, use the sustained residual on the available side. Never clear incomplete CAN/V2X pairs or infer malicious intent. Also test common-mode disagreement failure by giving the monitor the same changed signal. Report it separately and give it no credit as independent evidence.

Evaluate ordinary conditions, shifted motion/noise and an additional 20% whole-radio dropout applied without looking at labels, including positive cases. Measure recovery and cost in true alerts, false flags, recall, precision, review load, coverage and confirmed simulated receiver outcomes. Reuse the same receiver channel for all arms. No physical commands or real messages. Rank-only structure learning is separate from alerting.

These are exploratory software experiments with constructed prevalence and fault locations. A conditional gain with a new sensor is not a software-only improvement. A hypothesis about fault location cannot establish malicious intent. A physical trial would need separately timestamped captures and a trust boundary for the sender readout.
