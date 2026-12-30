# SUMO replication and evidence study | local evaluation plan

29 December 2026. The previous publication review and its results were known before this experiment. Two dry runs (SUMO seeds 114 and 115) checked traffic generation only. This plan was written before any evaluation scores. It is local, exploratory and has no external registration. Changes or execution failures must be documented.

## Questions

1. Can the released forest explain more cases by using packets received by 100 ms while preserving definitive 40 ms answers? Require at least 5 percentage points more observed coverage and no more than 1% observed mistakes among additions per road and channel before calling that comparison successful. Recheck the exact same examples in a single 100 ms pass.
2. Does independent evidence identify some otherwise hidden errors and outages? Measure wrong answers, withheld answers and new explanations. Challenge every added source assumption. Do not treat a distinct simulator as independent laboratory replication.

## Evaluation

Use Eclipse SUMO 1.26.0 at 10 Hz, native vehicle speed and longitudinal acceleration. Two corridors use signalized junctions with cross traffic (Krauss) and a variable-limit express road (IDM). Run 120 traffic seeds each, starting at 602000 and 604000, using the traffic.py configuration. Warm up 45 seconds. Require both selected vehicles A and B for 1,201 consecutive samples through 165 seconds inclusive. Abort on a missing record or a collision. Score every second after warmup, 120 checkpoints per seed. No turn or vehicle control claims. Do not drop a seed on the basis of classification results.

The intended source is A. Shuffle eight 15-second blocks per seed with two normal blocks and one each of cadence, local drift, radio drift, dual drift, shared-source error and radio outage. Cadence sends on even ticks only. Outage has no radio transmission. Shared error gives both primary channels B instead of A. At all other times both see A. Drift affects the reported deceleration, with a signed magnitude from 1.2 to 3.0 m/s² ramped over three seconds. Draw signs and magnitudes independently by channel. Use the native instantaneous acceleration with its sign reversed. Primary speed and rate errors are uniform within 0.12 m/s and 0.20 m/s². The separate sampled speed of A has error within 0.20 m/s and 10% unavailability. Its report takes 8–80 ms. Use an integer grid with one microunit precision. No labels or future samples enter inference.

Pair two SimPy 4.1.1 delivery profiles on identical reports and times. Local receipts take 5–22 ms. Radio messages occupy a single FIFO server for 4–12 ms with a further 6–32 ms transit delay. Under contention, background jobs take 120–300 ms, spaced 700–1,800 ms apart. Lose 2% of radio messages, add 105–205 ms transit delay independently with 8% probability. Drain the queue before logging. Retain source timestamps, transmission status, queue and receipt times. These are simulated telemetry logs, not measured end-to-end latency or a radio standard. Keep the profiles separate.

Use the saved 79-feature guarded forest and original calibration with both timely channels required. Score 40 ms, one pass at 100 ms and a review at 100 ms retaining definite 40 ms answers. Never change a historical action. Sample timestamps may not exceed the checkpoint. The comparison between a single late pass and review includes all differences, losses and reversals.

## Additional evidence available to a retrospective analyst only

Keep each definite review answer. Consider the following only on unanswered cases. No deployment claim.

- Receiver gap guesses outage if local data are current and the last three radio samples are absent at 100 ms. Compare to a complete source log certifying that none of those three samples was emitted. A missing log is inconclusive. A negative control drops receipt evidence from the sender check by substituting the receiver gap rule.
- Independent reference guesses shared error only when both current speeds differ from the reference on the same side by strictly more than 0.32 m/s. Check alternative controls. A reference copied from the same physical source as the primary channels cannot expose a shared error. A misbound reference to B instead of A can cause false accusations. Same delivery schedule and noise for all reference variants.
- Evaluate each source alone and in combination. Keep the same seven-label scoring, including wrong answers on true normal cases, and the number correct per scheduled case. These additions depend on trusted independent evidence. A run without either source must return the preceding review unchanged.
- Matched ambiguity test on all normal checkpoints. Pair a world with target A and an erroneous B reference with one where B is the intended target and both primaries report A in error. Both worlds supply identical primary and reference packets with opposite explanations. Separately compare the truthful and misbound references. Count eligible cases where A and B have measurably different speeds (>0.64 m/s). This constructed symmetry gives no prevalence estimate.

Estimate 95% intervals for paired coverage gain and added error using 2,000 whole-seed bootstrap samples per road, pairing profiles and methods. Condition on the frozen model. No correction for multiple comparisons. For zero denominators report an undefined rate. Zero observed mistakes do not guarantee future reliability. Retain the broad failure cases and report the assumptions necessary for any exact conditional result.
