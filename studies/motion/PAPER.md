# Retrospective attribution from bounded motion evidence

*Draft research supplement · VerdictTrace · 30 December 2026*

## Question and scope

When both the local and transmitted speed come from the wrong car, agreement between those channels can mislead the reviewer. A persistent error in a third speed reference can also make an otherwise healthy pair look wrong. We asked whether independently tracked displacement can recover correct shared-source diagnoses withheld by an error-tolerant speed rule. We evaluated a delayed review of recorded evidence. No inference about live control follows from these results.

## Decision and timing

The original reviewer and sender journal retain their definite decisions. For unresolved cases, the nominal vote uses eight observations. At least three votes must agree on the direction of the speed difference and exceed 0.32 m/s in both channels over all plausible packet ages. At least one supporting packet must have the required position evidence. The stricter guard additionally requires a certified vote with at least one channel beyond 1.32 m/s in the same direction for every feasible age. These premises depend on the packet speed and position referring to the same actor, an independently associated track, correct error and age limits, the stated two-lane geometry and a stable source over the vote. The motion review only revisits nominal positives withheld by that guard.

Let x be the measured longitudinal target position in metres, v the local end-of-tick speed in m/s and n = b − a. For a complete run of speeds and two observed endpoints we flag a contradiction if

**| x(b) − x(a) − 0.1 Σ v(k) | > 3.12 + 0.012n**, with k from a + 1 through b.

For a correctly associated track, the endpoint errors contribute at most 3 m in total. We allow 0.12 m for the whole interval’s mismatch between simulated displacement and discrete speed integration. The contribution of the bounded local speed error is at most 0.1 × 0.12n metres. The triangle inequality therefore excludes records generated entirely by in-bound target readings. Inferring a shared fault additionally requires that the simulated shared episode is the only possible cause of an out-of-bound local speed. An arbitrary local fault could explain the same mismatch outside this model.

Each side of a checkpoint is scanned in increasing outward radius. A running speed sum and two extrema of the position residual adjusted by the linear tolerance suffice to search all endpoint pairs in linear time. Missing speeds reset the run. Missing positions cannot be endpoints. A separate implementation enumerated endpoint pairs directly and agreed on both radii over 105,193 candidate evaluations, representing 25,519 distinct combinations of drive, checkpoint and track condition.

If the earliest detectable left and right contradictions have outer radii L and R, a shared tick must exist in each of [t−L+1, t] and [t+1, t+R]. If t were healthy, its clean run could contain at most L + R − 2 ticks. A separately justified minimum separation of L + R − 1 healthy ticks excludes this possibility. The 50-tick sides allow a starting position at t−50 and therefore need up to 99 healthy ticks. A constructed example with a clean run from tick 2 through 99 and two single-tick faults at 1 and 100 shows that the worst-case bound cannot be reduced using interval membership alone. The software defaults to no recovery without an adequate guarantee.

## Experiment

The primary sample comprises 300 SUMO 1.26.0 simulations with parallel tracks at 3.6 m separation, seeds 642000 through 642299. Each drive has one 15-second shared episode and 120 scored checkpoints after warm-up. An extra ±1 m/s reference offset was selected independently with probability 0.01 per five-second block. We compared rules on identical observations under radio congestion. We retained edge checkpoints, missing data and errors inherited from earlier stages. A second 300-drive set, seeds 644000 through 644299, alternates 30 and 14 m/s limits every 565 m to increase braking. The earlier 300 drives, seeds 638000 through 638299, were reserved for a separate retrospective comparison. Across these three sets, the displacement error stayed within 0.12 m in all 105,795,000 tested subintervals up to 50 ticks long across both actors. The largest absolute discrepancy was 0.1000033 m.

The target quantity is the number of correct shared-source diagnoses regained relative to the guard, divided by the number of correct nominal diagnoses withheld by it. This is a recovery fraction conditional on the earlier vote. Total coverage counts every answer, including incorrect answers. Intervals are 2.5th and 97.5th percentiles of 5,000 paired whole-drive resamples. They describe variability across simulated drives within this design. The main design was fixed locally before the fresh data were generated. It was not publicly preregistered.

## Results

In the primary sample, the nominal vote contributed 3,706 correct and 132 incorrect diagnoses after earlier stages abstained. The guard contributed 2,135 correct diagnoses and no errors. Delayed review increased this to 3,338 correct diagnoses and no new errors. It recovered 1,203 of 1,571 withheld correct cases (76.58%, 95% interval 74.35–78.70%). The net increase in correct answers had a paired interval of approximately 1,073 to 1,338. Recovery occurred on 213 of 300 drives. Overall coverage rose from 48.24% to 51.58%, with two earlier errors and 17,432 unanswered checkpoints. Of 4,500 shared cases left open by the earlier stages, the full review identified 3,338 (74.18%).

The median additional wait among recovered cases was 1.7 s, with a 90th percentile of 2.9 s. The five-second maximum is additional to the original 100 ms intake allowance. With symmetric limits of one, two and three seconds, the correct gains were 19, 542 and 1,021. Using the past alone regained 1,438 correct answers but added six errors. Forcing a +1 m/s reference offset over the available five seconds just after a fault ended produced 424 wrong past-only diagnoses and zero wrong two-sided diagnoses.

Under stronger braking the gain was 1,711 of 2,140 (79.95%, 95% interval 78.22–81.58%). Three earlier errors remained. On the archived drives the gain was 1,273 of 1,645 (77.39%). Of the 918 earlier cases with a recorded alternative explanation for the eight observations, the longer review recovered 712, comprising 101 of 113 discrete witnesses and 611 of 805 wider witnesses. The short-window ambiguity remains valid. The delayed reviewer observes additional data.

## Exploratory controls and falsification

After the planned comparison we tested motion without requiring a speed vote and the union of motion with the guard. These yielded 3,667 and 3,898 correct speed diagnoses under the primary conditions. Both had zero wrong speed additions there. Thus, the planned method is not established as the best-performing rule under ideal association. Under a +2 m/s drift in the track used by the motion step, each alternative produced 14,747 false positives against 126 for the planned method. When the reference and the track switched together to a nearby vehicle, the guarded and planned methods produced 328 and 888 wrong speed diagnoses, respectively. Correct association is a material assumption.

We then isolated the speed stage on 100 further trajectories, seeds 646000 through 646099. In ten paired windows per drive we imposed a persistent ±1 m/s extra reference error and a healthy interval between two shared episodes. With only one second of healthy time, wrongly assuming 9.9 s produced 969 false diagnoses among 1,000 healthy checkpoints. Restricting the guarantee to one second produced none. In the paired continuous-fault control this restriction retained 573 correct calls, equal to the guard and below the 784 calls available under a valid 9.9 s guarantee. The diagnostic is deliberately enriched for misleading cases, uses full observations and bypasses both earlier stages. It cannot estimate the incidence of these errors in a complete system.

## Interpretation and open work

The evidence supports a conditional recovery result in a bounded simulation. It also identifies two ways to invalidate the interpretation, namely correlated track errors and repeated faults with inadequate separation. Zero observed errors in selected conditions provides no general bound on error rates. The next prospective test should first establish independent evidence for target continuity and a lower bound on fault separation, then compare a rule that declines unsupported cases against both the guard and the simpler alternatives on held-out road geometries. A separate team or data source is still needed for independent replication.

## Where to check the numbers

- Main and braking metrics, delays and intervals appear in results/standard/summary.json and results/braking/summary.json under comparisons, block_glitch/busy.
- The archived overlap is in results/archive/summary.json under ambiguity, busy. Prior witnesses are in reference/witnesses.json.gz.
- The examples and direct-check totals appear in each batch’s independent.json. Exploratory vote comparisons use controls.json.
- The isolated timing experiment appears in gap_results/gap_summary.csv. The exact boundary example is in test_boundaries.py. The endpoint critique is documented in PROTOCOL_NOTE.md.
