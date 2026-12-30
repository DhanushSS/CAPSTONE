# Checkpoint attribution without a minimum interval between shared faults

*VerdictTrace technical supplement · 30 December 2026 · Simulation study*

## Scope

A shared-source error means that the two primary channels report another vehicle’s speed. A previous procedure looked for contradictory travel on both sides of a checkpoint. That procedure can cross a healthy interval between two separate errors. We instead test the compatibility of the two primary readings at the checkpoint alone. Earlier classifier and sender-journal decisions are preserved. Each speed method is an alternative applied to the remaining open cases.

The new method changes what is observed. It assumes the reference service supplies a reliable acquisition tick and the target lane centre is known in the simulation frame. These were unavailable to the earlier vote in this form. The experiment therefore compares complete observation and decision procedures. It does not isolate a pure algorithmic advantage.

## Model and conditional argument

Let k be a 100 ms tick, v(k) the target’s true speed, and b the additional error of the independent speed reference over a given reporting block. A reference packet reports position and speed together at acquisition tick k. Its measurement errors are bounded by 1.5 m per coordinate and 0.20 m/s. Each local and radio speed has at most 0.12 m/s error relative to its selected source. The target stays in a straight lane at lateral coordinate 0 m. The other lane is 3.6 m away. The measured lateral position of a packet from the other vehicle is at least 2.1 m from the target lane centre, so only packets within 1.5 m are retained. This relies on correct map registration and paired position and speed. Speed and position from different actors can defeat it.

At the checkpoint t, intersect both primary speed intervals of radius 0.12 m/s with the nonnegative speeds. Denote the intersection by I. Missing measurements or an empty I cause abstention. No primary measurement from another tick enters this test. A faulty reference packet, an unmodelled speed sensor failure or a wrong lane must not automatically be interpreted as a shared fault.

For the planned rule let w(k) = v(k) + b, with |b| ≤ 1 m/s within one block of 50 reporting slots. Let L(k) and U(k) bound w(k). Each reference measurement supplies an interval of radius 0.20 m/s at its own acquisition time. Propagate bounds forward and backward using an absolute speed increment limit of 0.450001 m/s per tick. A separate bounded-error control allows the offset to vary arbitrarily within ±1 m/s. It propagates speed intervals of radius 1.20 m/s without integrating positions.

For each two retained position observations x(i), x(j) at times i < j, let n = j − i and Δx = x(j) − x(i). The end-of-tick integration tolerance is 0.12 m for the entire subinterval. Two endpoint errors contribute at most 3 m. Therefore a necessary interval for the common offset is

- Lower bound of (Σ L(k) − 10 Δx − 31.2) / n.
- Upper bound of (Σ U(k) − 10 Δx + 31.2) / n.

Each sum runs from i + 1 through j. Intersect the bounds over every pair no more than 50 ticks apart, clip to the permitted offset range and use outward integer rounding. Repeated acquisition ticks constrain position consistency but contribute no displacement duration. If the remaining interval is [b₋, b₊], the target must lie in [L(t) − b₊, U(t) − b₋] intersected with nonnegative speeds. Withhold on inconsistent reference data. Diagnose a shared fault only if this target interval is disjoint from the nonempty I.

Under those premises a non-shared reading would contain the true target speed in both intervals. Disjointness excludes this explanation. Identifying the error specifically as shared relies on the simulation’s fault catalogue. The argument has no term for the duration of an earlier or later primary error. It is conditional on the reference bounds, timing and identity. It cannot establish those premises from agreement alone.

## Benchmark and transfer

The primary comparison used 300 SUMO drives (648000–648299) with 120 scored checkpoints per drive. A congested radio was paired with a clear link. In the primary condition the extra reference error was ±1 m/s with probability 0.01 per five-second block and zero otherwise. Actual offsets affected 69 of 7,200 blocks. The full-block calculation uses up to four additional seconds after the standard 100 ms evidence deadline at these one-second checkpoints. The median extra time among new standard primary diagnoses was two seconds. Both radio conditions and all interventions reuse the same drives.

The 200 additional stop-and-start drives (650000–650199) use a separate discrete motion generator that includes complete stops and independent acceleration phases. Both motion sets share the upper-level packet, fault and scoring code. The observed speed increments stayed within the limit. Displacement mismatches over 58,775,000 tested intervals across both vehicles were at most 0.1000033 m. Neither bound is asserted for arbitrary trajectories.

| Congested link, occasional offsets | Standard correct / wrong | Stop and start correct / wrong |
| --- | ---: | ---: |
| Original vote | 3,594 / 136 | 2,419 / 89 |
| Stricter guard | 1,918 / 0 | 2,267 / 0 |
| Earlier two-sided rule | 3,209 / 0 | 2,390 / 0 |
| Unknown acquisition time within three ticks | 418 / 0 | 1,790 / 0 |
| Exact time, arbitrary bounded offset | 1,306 / 0 | 1,998 / 0 |
| Fixed offset with current and earlier reports only | 1,673 / 0 | 2,039 / 0 |
| Fixed offset with the full block | 2,368 / 0 | 2,137 / 0 |
| Full block with late radio allowed, exploratory | 2,915 / 0 | 2,615 / 0 |

The planned full-block rule lost 841 correct additions relative to the previous two-sided review (95% paired whole-drive percentile interval −927 to −755). Relative to the guard it gained 450 (338 to 557). On the second motion model it lost 253 relative to the two-sided method (−306 to −202) and 130 relative to the guard (−185 to −77). Intervals use 5,000 resamples of entire drives. The overall answer rates were 49.64% and 51.48% under the planned rule, with three earlier errors in each set.

Of the 1,144 correct cases lost to the two-sided rule in the first sample, 576 lacked a timely radio sample and 568 had overlapping speed ranges. The new rule separately identified 303 cases missed by the two-sided rule. The exploratory replay waited up to one second longer for the original radio sample, adding 547 correct calls. In 94 of those calls the packet arrived after the block’s normal evidence deadline. The more restrictive three-value offset model produced 3,893 correct additions with no errors on the original offsets, then 3,342 wrong additions on paired uniform fixed offsets. We exclude that shortcut from the recommendation.

## Timing and changing error

We reused 100 trajectories (646000–646099) with a forced ±1 m/s extra reference error, complete primary observations and no upstream stages. For a one-second healthy gap between faults the original two-sided review made 969 false diagnoses in 1,000 checks. The new fixed-offset rule made none. A 100 ms fault was detected in 894 of 1,000 checks, against 124 for the earlier rule. These paired cases intentionally violate the earlier timing assumption. They are not prevalence estimates.

Changing the offset from +0.4 to −0.4 m/s halfway through every reporting block produced 1,294 wrong additions in the standard fixed-offset rule. We then tested a model permitting one change anywhere in a block. At least one of the two overlapping report sets [1,t] and [t,50] has a constant offset in that model. Intersect each side’s target interval with the whole-block bounded-error interval and retain their union. A side with no observations cannot exclude any speed allowed by the bounded model. Reject incompatible constant sides, withhold if no support remains, and require disjointness from all surviving components. The true constant side contains the healthy target speed under these assumptions.

On the original step condition this exploratory rule made 1,464 correct additions and zero wrong additions. The bounded comparison made 1,368 and zero. On 100 additional trajectories (652000–652099) we compared 12,000 shared observations with 12,000 paired healthy controls for each profile. With a single change at a random report boundary, the new rule produced 10,258 correct and zero wrong diagnoses. The bounded comparison produced 10,087 and zero. With two changes the one-change model made 147 errors while the simpler bounded model made none. The new trajectories use the stop-and-start generator and bypass the earlier stages.

## Limits and falsification

An explicit pair of worlds in test_checkpoint.py yields identical observations. In the first, the true target travels at 21 m/s and both primary readings follow a neighbour at 20 m/s. In the second, the target travels at 20 m/s and the primary readings are healthy, but both position records drift by +1 m/s and the reference speed is high by the same amount. An observer with those inputs cannot distinguish the two cases. The fixed-offset method with a second-track veto made 7,557 errors in the corresponding standard common-drift stress. A separate bounded rule ignored the corrupted longitudinal positions and made none there. It still failed when packet positions and speeds referred to different vehicles.

This supports a conditional attribution result. It does not justify broad superiority, a real-world safety guarantee or an unqualified novelty claim. The strongest remaining test is a held-out source of simulated telemetry with verified acquisition, pairing and queue semantics independent of this implementation.

## Evidence map

- The two summary.json files contain method counts, paired differences, confidence intervals, delays and example records under comparisons and examples. decisions.csv.gz contains the underlying observation ranges and added labels.
- audit.py directly enumerates raw endpoint pairs and reconstructs the 120,000 main-condition records across both links. The two audit.json files give comparison totals. This checks the implementation within the same lab.
- The radio experiment and the three-value sensitivity are in followup.json and followup.csv.gz. The paired gap trials are in results/timing/timing.csv. The change experiment is in results/switching/switching.json.
- PLAN.md precedes main generation. FOLLOWUP.md was added after partial scores. STEP_PLAN.md followed the original changing-bias failure and preceded the fresh change experiment. All plans are local.
