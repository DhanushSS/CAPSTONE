# DYNOTEARS review-ranking comparison

This design was fixed before inspecting seeds 56–60. Use the existing frozen detector and its labels only for scoring. Repeat with each seed. No ranking rule may change a verdict, add an eligible event, request a hold or change the signed record.

## Method

We implement the joint linear structural vector autoregression in [Pamfil et al., AISTATS 2020, sections 2.1–2.2](https://proceedings.mlr.press/v108/pamfil20a.html). The in-window measurements, review score and experimental design below are specific to this lab.

- Form consecutive 400 ms intervals from each six-second event. For each layer use time-weighted mean longitudinal acceleration and average acceleration inferred from speed change. Use exact endpoints, matching actor and lane, and only observations received by the event deadline. Reject conflicting duplicate samples. Skip intervals with missing endpoints. Never bridge a gap, event or drive. Require at least four valid pairs of adjacent intervals and both detector inputs.
- Pool all eligible **training** pairs without labels. Standardize each of the four variables using training values. Fit a one-lag model with contemporaneous matrix W and lag matrix A. Minimize mean squared reconstruction loss divided by two plus separate L1 penalties of 0.05. Enforce zero diagonal and acyclicity on W using the matrix exponential constraint, an augmented Lagrangian and L-BFGS-B. Keep lagged self-edges. Remove absolute weights below 0.05 and check acyclicity again. Report convergence and support. Stop on invalid fits.
- Each eligible event receives the root mean square of its standardized structural residual across all valid pairs and variables. Its empirical training percentile contributes up to 0.04 to the raw priority, capped at 1. A missing or unusable pair leaves the original score unchanged. This priority is advisory.
- Compare raw detector score, the existing timing bonus and the DYNOTEARS residual bonus on the first four complete drives from each evaluation split. Use precisely the same review events and ten slots total per seed. Break ties by tick, drive and event ID. Freeze all three orders before looking up evaluation labels. Report true positives in the selected ten, precision, changed priorities and replaced selections. File order and ties can affect results.

## Limits

The simulator supplies repeated synthetic patterns and common motion inputs. Shared motion, missing readings, synchronized clocks and shifts in the training pool can distort coefficients. The learned graph describes conditional associations under this linear model. It cannot establish malicious intent or identify a physical cause. The top-ten comparison measures review yield on eight drives per seed. It says nothing about physical prevention, human time saved or fleet-wide performance. Highly ranked events can already saturate at 1, leaving no room for either bonus to improve the ordering.

## Exploratory follow-up after observing the top-ten ceiling

All three methods filled all 50 slots with labelled positives. To check a larger, more difficult budget, reuse the frozen model on every eligible review window in each evaluation split. Select the top half of that split's review queue, rounded down, independently for every seed. This second budget was chosen after observing the top-ten result. It is a sensitivity analysis on the same drives and is reported separately. No cutoff, bonus or fit was changed.
