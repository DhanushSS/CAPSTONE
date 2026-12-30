# VerdictTrace | What persistent reference error can hide

**30 December 2026 · Research supplement · Simulation only**

## Decision

Keep the guarded rule as a research option when a false shared-source diagnosis is costly and the speed, identity and timing assumptions can be defended. The original rule retains substantially more correct answers when measurement noise is small. Without support for the physical assumptions, use the earlier review and trustworthy journal alone. GitHub 6.1.1 is unchanged.

The primary result is a trade-off. On 300 new congested-link drives with 1% probability of an extra ±1 m/s reference error per five-second block, the guard avoided 110 incorrect speed diagnoses and withheld 1,645 correct ones. It recovered 457 correct diagnoses relative to raising the threshold on every vote. The earlier review still contributed one error.

## What the test measures

Two speed channels, local and radio, sometimes both report the speed of another car. VerdictTrace calls this a shared-source fault. One possible clue is a persistent disagreement with an independently associated reference. A reference that is itself persistently biased can produce similar readings.

We scored 300 archived and 300 new SUMO drives, each with 120 checkpoints. Each drive was reused with two radio conditions and either eight or eleven observation conditions. The 1,368,000 rows cover 72,000 underlying checkpoints. A drive is the resampling unit. All inputs and labels are synthetic. Every algorithm retains earlier definite decisions. A speed addition is a newly reported shared-source fault after the original classifier and the journal have both abstained. Coverage is total answers divided by 36,000 checkpoints for each batch, condition and link. No manual labelling or external roadway observations enter this test.

### Main result on the new drives

| Congested link | Correct speed additions | Wrong speed additions | All answers | Coverage | All errors |
|---|---:|---:|---:|---:|---:|
| Earlier stages only | 0 | 0 | 15,292 | 42.48% | 1 |
| Original | 3,646 | 110 | 19,048 | 52.91% | 111 |
| Wide | 1,544 | 0 | 16,836 | 46.77% | 1 |
| Guarded | 2,001 | 0 | 17,293 | 48.04% | 1 |

The original classifier answered 11,052 times. The journal added 4,240 answers without adding an error. Of the 20,708 remaining checks, 4,500 were truly shared-source faults. The guard retained 54.88% of the original rule’s correct additions. It answered 4.88 percentage points fewer of all checkpoints. With a benefit of one per correct answer, zero for withholding and penalty P for a wrong answer, the guard’s advantage over the original is 110P − 1,645. The break-even penalty is about 14.95. This is an illustrative preference, with no measured real-world costs.

In 5,000 paired whole-drive bootstrap resamples the 95% percentile intervals, rounded to nearest counts, were 71–152 for errors avoided, 1,487–1,806 for correct answers withheld and 368–545 for correct answers recovered over the wide rule. These intervals describe the selected synthetic drive population. They do not bound real-world risk.

We imposed 68 affected blocks out of 7,200 on 62 of the 300 new drives. Within those 340 checkpoint seconds the original rule added 44 correct and 110 wrong speed answers. The guard added 28 correct and zero wrong answers. Thus 1,629 of the 1,645 correct answers lost occurred outside the affected blocks. The guard did not know which blocks were affected. Giving it that knowledge would change the problem.

| Other comparisons under the same error process | Original correct / wrong | Wide correct / wrong | Guarded correct / wrong |
|---|---:|---:|---:|
| New, clear link | 4,023 / 102 | 1,704 / 0 | 2,189 / 0 |
| Archived, congested | 3,610 / 173 | 1,510 / 0 | 1,982 / 0 |
| Archived, clear | 3,981 / 175 | 1,694 / 0 | 2,182 / 0 |

### Why one stronger vote can help

The original rule uses five candidate references in eight ticks, retaining possible sampling ages from zero to 300 ms in 100 ms steps. It requires three votes in the same direction. A vote needs a measured position match and both primary speeds must differ in that direction by more than 0.32 m/s at every surviving age. Missing positions keep an age possible. A missing speed at a possible age cancels the vote.

At least one supporting packet must exclude the other vehicle. Intersect all observed lateral positions of the target expanded by ±1.5 m. Expand the packet lateral position by the same amount. The maximum compatible separation of the two intervals must be strictly less than 3.6 m. This assumes two fixed tracks at least 3.6 m apart, bounded errors, an independently associated target and jointly measured packet speed and position. The candidate ages must include the true time, and the state must be consistent over the evidence window.

The guard requires this same position-certified vote to have a larger discrepancy. In the agreed direction, for each possible age take the larger of the two primary discrepancies. The smallest of those values must strictly exceed 1.32 m/s. The channel showing the larger discrepancy may vary by age. The other two votes retain the original 0.32 m/s rule. The wide comparator requires both channels above 1.32 m/s on all three supporting votes, at least one certified.

Under the non-shared explanation, at the true sampling time each primary is within 0.12 m/s of the target speed. A correctly associated reference is within 0.20 m/s plus 1.00 m/s of additional error. Both discrepancies are therefore at most 1.32 m/s at that time. Certification ensures the vote belongs to the correct car, and the position and age conditions retain the true time. A strict excess on either channel at every feasible time excludes this explanation under the assumptions. The statement applies only to the added speed claim. It cannot correct earlier mistakes or establish that the model assumptions hold in traffic.

### What still fails

| New drives on the congested link | Original wrong additions | Wide | Guarded |
|---|---:|---:|---:|
| Ordinary noise, correct association | 0 | 0 | 0 |
| Switch to nearby car | 0 | 0 | 0 |
| Nearby switch with five-second errors | 101 | 0 | 0 |
| Extra error uniformly sampled within ±1 m/s every slot | 2,647 | 0 | 0 |
| Track and packet follow the same wrong car | 1,099 | 223 | 338 |
| Speed and position come from different cars | 1,094 | 223 | 337 |
| Lateral observation geometry uses 2.8 m while rule assumes 3.6 m | 291 | 30 | 55 |
| Extra errors reach ±1.5 m/s in selected blocks | 110 | 74 | 110 |

These conditions are imposed stresses. The deliberately broken cases evaluate the consequence of mistakenly trusting the assumptions. When the necessary evidence is unavailable, guard.review preserves the previous answer by default. Repeated votes are correlated. Empirical zero counts offer no blanket safety guarantee.

## Alternative explanations for the withheld cases

This follow-up was designed after reading the main results. The question is whether the observations alone actually distinguish a shared-source fault from a biased reference. We reconstructed the original eight ticks for every correct claim the guard withheld, including the observations outside the five voting slots. We searched for a second physical interpretation, holding the visible speed and position readings fixed.

For each window we tried an alternative target with one constant nonnegative speed v, fixed lateral position and longitudinal position x(t) = x₀ + tv/10 at tick t. Both primary readings must agree with v to within 0.12 m/s. All received references must agree with v plus a single constant bias to within 0.20 m/s. Each paired position must fit within ±1.5 m per axis. Packet sampling may occur at the reported tick or one tick earlier. Missing fields provide no evidence.

The solver intersects the speed constraints, then checks packet ages by branching. For every pair of longitudinal observations at assumed ticks i and j, the compatible starting positions overlap exactly when the absolute value of (xⱼ − xᵢ) − (j − i)v/10 is at most 3 m, since each endpoint has a 1.5 m error allowance. Pairwise intersection suffices for a common point among intervals on a line. The solver uses integer millionths of SI units and tenths of a micrometre for the initial position. A separate check substitutes each returned trajectory into every available raw measurement without invoking the search.

| Withheld correct claims | Total | Fit a bias of −1, 0 or +1 m/s | Fit another bias within ±1 m/s | No example found |
|---|---:|---:|---:|---:|
| New, congested | 1,645 | 113 | 805 | 727 |
| New, clear | 1,834 | 119 | 909 | 806 |
| Archived, congested | 1,628 | 156 | 694 | 778 |
| Archived, clear | 1,799 | 170 | 769 | 860 |

At least 918 of 1,645 new congested-link windows (55.81%) admit a concrete second explanation under the broader bounded-error model. Only 113 of those fit the exact discrete offset choices used in the block simulator. The 805 others require the more general interval assumption for this search. A missing example does not establish unique identification. These local alternatives need not reproduce the upstream classifier history, SUMO route dynamics, a single coherent 120-second trajectory or the generator’s probability distribution.

**Example.** On drive 638040 at second 73 the generator labelled the case shared. A different target at a constant 24.486015 m/s with a +1 m/s biased reference also fits all measured fields. A feasible starting x is 2514.2926372 m and y is −0.082208 m. The packet lags in ticks are 0, 0, 0, 0, 1, 1, 0, 0. The underlying measurements are in results/examples.json. No additional sensor or hardware was assumed.

## Independent implementation and limits

Gemini returned Python code from a text-only specification in a signed-in temporary web conversation. The UI displayed Neon Medium. No stable model version was verified. The existing code, project identifiers, drives, labels and sample answers were withheld. We preserved the response as gemini_rule.py and froze it before comparing predictions. Antigravity’s CLI supplied no analysis. No NVIDIA service was used.

All 11 selected examples matched, including six abstentions. The second implementation matched all 306,872 eligible calls in the archived drives and 423,148 in the new drives. The other 637,980 rows had an earlier decision and were excluded from the agreement denominator. The first ten fields of all 576,000 archived rows also matched their recorded values. The implementation check covers only the original shared-source rule. It does not independently check the new guard, scenario generation or labels. A model can reproduce a flawed specification exactly. This work has no independent human review or external dataset validation.

A useful next test would give the algorithm longer observation histories to check whether the proposed alternative trajectory remains possible across consecutive windows. Hold the speed and position error limits fixed and evaluate on new simulated trajectories with braking, turns and independently generated reference errors. Keep claims about novelty and publication provisional until that evidence and a literature comparison are available.
